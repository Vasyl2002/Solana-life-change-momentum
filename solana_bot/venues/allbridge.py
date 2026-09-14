from __future__ import annotations

import logging
from dataclasses import dataclass

from solana_bot.config import Settings
from solana_bot.curve import swap_out
from solana_bot.edge import edge, is_fat_hit, size_for_sol
from solana_bot.http import Http
from solana_bot.links import allbridge_url, canonical_chain
from solana_bot.models import Quote
from solana_bot.oracles import Oracles
from solana_bot.universe import Universe

log = logging.getLogger("solana_bot.allbridge")


@dataclass(slots=True)
class Pool:
    chain: str
    symbol: str
    token: str
    decimals: int
    amp: float
    token_balance: float
    vusd_balance: float
    fee: float
    can_swap: bool

    @property
    def tvl_usd(self) -> float:
        # vUSD is ~$1 accounting unit; tokenBalance is in human units already.
        return self.token_balance + self.vusd_balance


def _human(raw: str | int | float, decimals: int) -> float:
    try:
        return float(raw) / (10 ** decimals)
    except (TypeError, ValueError):
        return 0.0


def _parse_pools(payload: dict) -> list[Pool]:
    pools: list[Pool] = []
    for chain, info in payload.items():
        if not isinstance(info, dict):
            continue
        for tok in info.get("tokens") or []:
            if not isinstance(tok, dict):
                continue
            flags = tok.get("flags") or {}
            pi = tok.get("poolInfo") or {}
            decimals = int(tok.get("decimals") or 6)
            try:
                amp = float(pi.get("aValue") or 0)
            except (TypeError, ValueError):
                amp = 0.0
            token_bal = _human(pi.get("tokenBalance") or 0, decimals)
            vusd_bal = _human(pi.get("vUsdBalance") or 0, decimals)
            try:
                fee = float(tok.get("feeShare") or 0)
            except (TypeError, ValueError):
                fee = 0.0
            # feeShare=1 in Allbridge payload is 0.1% in some versions; treat >1 as bps-like.
            if fee > 0.05:
                fee = min(fee / 1000.0, 0.01)
            pools.append(
                Pool(
                    chain=str(chain),
                    symbol=str(tok.get("symbol") or ""),
                    token=str(tok.get("tokenAddress") or ""),
                    decimals=decimals,
                    amp=amp if amp > 0 else 20.0,
                    token_balance=token_bal,
                    vusd_balance=vusd_bal,
                    fee=fee,
                    can_swap=bool(flags.get("swap", True) and flags.get("pool", True)),
                )
            )
    return pools


def _to_vusd(pool: Pool, dx: float) -> float:
    return swap_out(pool.token_balance, pool.vusd_balance, dx, pool.amp, pool.fee)


def _from_vusd(pool: Pool, dvusd: float) -> float:
    return swap_out(pool.vusd_balance, pool.token_balance, dvusd, pool.amp, pool.fee)


async def scan_allbridge(
    http: Http,
    settings: Settings,
    oracles: Oracles,
    uni: Universe,
) -> list[Quote]:
    try:
        data = await http.get_json(f"{settings.allbridge_base}/token-info")
    except Exception as exc:
        log.warning("allbridge token-info failed: %s", exc)
        return []
    if not isinstance(data, dict):
        return []

    pools = [p for p in _parse_pools(data) if p.can_swap]
    sol_pools = [p for p in pools if p.chain == "SOL"]
    hits: list[Quote] = []
    sol_usd = oracles.sol_usd()
    if sol_usd <= 0:
        return hits

    watch_mints = {t.mint for t in uni.watch}
    watch_symbols = {t.symbol.upper() for t in uni.watch}

    # Same-chain Solana pool swaps (the Allbridge USDT→USDC class of bug).
    for src in sol_pools:
        if src.token not in watch_mints and src.symbol.upper() not in watch_symbols:
            continue
        if src.tvl_usd < settings.min_pool_tvl_usd:
            continue
        src_token = uni.get(src.token)
        src_px = oracles.usd(src.token) if src_token else None
        if src_px is None and src.symbol.upper() in {"USDC", "USDT", "PYUSD", "USDG", "USDS", "USD1", "USDE"}:
            src_px = 1.0
        if not src_px:
            continue
        human_in = size_for_sol(sol_usd, src_px, settings.quote_sol_amount)
        if human_in <= 0 or human_in > src.token_balance * 0.15:
            continue
        vusd = _to_vusd(src, human_in)
        if vusd <= 0:
            continue
        for dst in sol_pools:
            if dst.token == src.token:
                continue
            if dst.token not in watch_mints and dst.symbol.upper() not in watch_symbols:
                continue
            if dst.tvl_usd < settings.min_pool_tvl_usd:
                continue
            out = _from_vusd(dst, vusd)
            if out <= 0:
                continue
            dst_px = oracles.usd(dst.token)
            if dst_px is None and dst.symbol.upper() in {"USDC", "USDT", "PYUSD", "USDG", "USDS", "USD1", "USDE"}:
                dst_px = 1.0
            if not dst_px:
                continue
            in_usd = human_in * src_px
            out_usd = out * dst_px
            if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
                continue
            hits.append(
                Quote(
                    venue="Allbridge Core",
                    venue_detail=f"SOL pool {src.symbol}→{dst.symbol}",
                    pair=f"{src.symbol}/{dst.symbol}",
                    from_symbol=src.symbol,
                    to_symbol=dst.symbol,
                    from_mint=src.token,
                    to_mint=dst.token,
                    amount_in=human_in,
                    amount_out=out,
                    in_usd=in_usd,
                    out_usd=out_usd,
                    edge=edge(in_usd, out_usd),
                    quote_kind="swap-pool",
                    from_chain="solana",
                    to_chain="solana",
                    url=allbridge_url(),
                )
            )

    # Cross-chain: Solana pool vs same-symbol pool on another chain.
    by_symbol: dict[str, list[Pool]] = {}
    for p in pools:
        by_symbol.setdefault(p.symbol.upper(), []).append(p)
    for symbol, group in by_symbol.items():
        sol = next((p for p in group if p.chain == "SOL"), None)
        if sol is None or sol.tvl_usd < settings.min_pool_tvl_usd:
            continue
        if sol.token not in watch_mints and symbol not in watch_symbols:
            continue
        src_px = oracles.usd(sol.token) or (1.0 if symbol in {"USDC", "USDT"} else None)
        if not src_px:
            continue
        human_in = size_for_sol(sol_usd, src_px, settings.quote_sol_amount)
        if human_in <= 0 or human_in > sol.token_balance * 0.15:
            continue
        vusd = _to_vusd(sol, human_in)
        for dst in group:
            if dst.chain == "SOL" or dst.tvl_usd < settings.min_pool_tvl_usd:
                continue
            out = _from_vusd(dst, vusd)
            if out <= 0:
                continue
            # Same-symbol stables: dest fair ~ $1 unless we have a better oracle.
            dst_px = 1.0 if symbol in {"USDC", "USDT", "PYUSD", "USDG", "USDS", "USD1", "USDE"} else src_px
            in_usd = human_in * src_px
            out_usd = out * dst_px
            if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
                continue
            hits.append(
                Quote(
                    venue="Allbridge Core",
                    venue_detail=f"bridge SOL→{dst.chain} {symbol}",
                    pair=f"{symbol} SOL/{dst.chain}",
                    from_symbol=symbol,
                    to_symbol=symbol,
                    from_mint=sol.token,
                    to_mint=dst.token,
                    amount_in=human_in,
                    amount_out=out,
                    in_usd=in_usd,
                    out_usd=out_usd,
                    edge=edge(in_usd, out_usd),
                    quote_kind="bridge-out",
                    from_chain="solana",
                    to_chain=canonical_chain(dst.chain),
                    url=allbridge_url(),
                )
            )
    return hits
