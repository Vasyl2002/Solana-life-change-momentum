from __future__ import annotations

import asyncio
import logging

from solana_bot.config import Settings
from solana_bot.edge import edge, is_fat_hit, raw_amount, size_for_sol
from solana_bot.http import Http
from solana_bot.models import Quote
from solana_bot.oracles import Oracles
from solana_bot.tokens import (
    BRIDGE_SOLANA,
    CHAIN_IDS,
    DUMMY_EVM,
    DUMMY_SOL,
    EVM_USDC,
    EVM_USDT,
    USDC,
    USDT,
)
from solana_bot.universe import Universe

log = logging.getLogger("solana_bot.lifi")


def _dest(chain: str, src_mint: str) -> tuple[str, str]:
    if src_mint == USDT.mint:
        return EVM_USDT.get(chain, EVM_USDC[chain]), "USDT" if chain in EVM_USDT else "USDC"
    return EVM_USDC[chain], "USDC"


async def scan_lifi(
    http: Http,
    settings: Settings,
    oracles: Oracles,
    uni: Universe,
) -> list[Quote]:
    hits: list[Quote] = []
    sol_usd = oracles.sol_usd()
    if sol_usd <= 0:
        return hits
    usdc_px = oracles.usd(USDC.mint) or 1.0

    tasks = []
    for src in BRIDGE_SOLANA:
        src_px = oracles.usd(src.mint)
        if not src_px:
            continue
        human_in = size_for_sol(sol_usd, src_px, settings.quote_sol_amount)
        raw_in = raw_amount(human_in, src.decimals)
        if raw_in <= 0:
            continue
        for chain in settings.bridge_chains:
            if chain not in CHAIN_IDS:
                continue
            dest, dest_sym = _dest(chain, src.mint)
            dest_raw = raw_amount(size_for_sol(sol_usd, usdc_px, settings.quote_sol_amount), 6)
            tasks.append(
                _one_leg(
                    http,
                    settings,
                    src.symbol,
                    src.mint,
                    dest,
                    dest_sym,
                    chain,
                    str(raw_in),
                    str(dest_raw),
                )
            )
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, list):
            hits.extend(item)
        elif isinstance(item, Exception):
            log.debug("lifi leg failed: %s", item)
    return hits


async def _one_leg(
    http: Http,
    settings: Settings,
    src_symbol: str,
    src_mint: str,
    dest: str,
    dest_sym: str,
    chain: str,
    raw_in: str,
    dest_raw: str,
) -> list[Quote]:
    out: list[Quote] = []
    q = await _quote(
        http,
        settings,
        from_chain=CHAIN_IDS["solana"]["lifi"],
        to_chain=CHAIN_IDS[chain]["lifi"],
        from_token=src_mint,
        to_token=dest,
        from_amount=raw_in,
        from_address=DUMMY_SOL,
        to_address=DUMMY_EVM,
    )
    hit = _from_quote(
        q,
        settings,
        src_symbol,
        dest_sym,
        src_mint,
        dest,
        "bridge-out",
        from_chain="solana",
        to_chain=chain,
    )
    if hit:
        out.append(hit)
    q2 = await _quote(
        http,
        settings,
        from_chain=CHAIN_IDS[chain]["lifi"],
        to_chain=CHAIN_IDS["solana"]["lifi"],
        from_token=dest,
        to_token=src_mint,
        from_amount=dest_raw,
        from_address=DUMMY_EVM,
        to_address=DUMMY_SOL,
    )
    hit = _from_quote(
        q2,
        settings,
        dest_sym,
        src_symbol,
        dest,
        src_mint,
        "bridge-in",
        from_chain=chain,
        to_chain="solana",
    )
    if hit:
        out.append(hit)
    return out


async def _quote(
    http: Http,
    settings: Settings,
    *,
    from_chain: int,
    to_chain: int,
    from_token: str,
    to_token: str,
    from_amount: str,
    from_address: str,
    to_address: str,
) -> dict | None:
    url = f"{settings.lifi_base}/v1/quote"
    try:
        return await http.get_json(
            url,
            params={
                "fromChain": from_chain,
                "toChain": to_chain,
                "fromToken": from_token,
                "toToken": to_token,
                "fromAmount": from_amount,
                "fromAddress": from_address,
                "toAddress": to_address,
                "slippage": 0.03,
            },
        )
    except Exception as exc:
        log.debug("lifi %s→%s: %s", from_chain, to_chain, exc)
        return None


def _from_quote(
    data: dict | None,
    settings: Settings,
    from_sym: str,
    to_sym: str,
    from_mint: str,
    to_mint: str,
    kind: str,
    *,
    from_chain: str,
    to_chain: str,
) -> Quote | None:
    if not isinstance(data, dict) or data.get("message"):
        return None
    est = data.get("estimate") or {}
    try:
        in_usd = float(est.get("fromAmountUSD") or 0)
        out_usd = float(est.get("toAmountUSD") or 0)
    except (TypeError, ValueError):
        return None
    if in_usd <= 0 or out_usd <= 0:
        return None
    if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
        return None
    action = data.get("action") or {}
    from_tok = action.get("fromToken") or {}
    to_tok = action.get("toToken") or {}
    from_dec = int(from_tok.get("decimals") or 0)
    to_dec = int(to_tok.get("decimals") or 0)
    amount_in = float(est.get("fromAmount") or 0) / (10 ** from_dec if from_dec else 1)
    amount_out = float(est.get("toAmount") or 0) / (10 ** to_dec if to_dec else 1)
    tool = str(data.get("tool") or "Li.Fi")
    src_addr = str(from_tok.get("address") or from_mint)
    dst_addr = str(to_tok.get("address") or to_mint)
    return Quote(
        venue="Li.Fi",
        venue_detail=tool,
        pair=f"{from_sym}/{to_sym}",
        from_symbol=from_sym,
        to_symbol=to_sym,
        from_mint=src_addr,
        to_mint=dst_addr,
        amount_in=amount_in,
        amount_out=amount_out,
        in_usd=in_usd,
        out_usd=out_usd,
        edge=edge(in_usd, out_usd),
        quote_kind=kind,
        from_chain=from_chain,
        to_chain=to_chain,
        url="https://jumper.exchange/",
    )
