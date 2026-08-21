from __future__ import annotations

import asyncio
import logging

from solana_bot.config import Settings
from solana_bot.edge import edge, is_fat_hit, size_for_sol
from solana_bot.http import Http
from solana_bot.models import Quote, Token
from solana_bot.oracles import Oracles
from solana_bot.tokens import BRIDGE_SOLANA, EVM_USDC, EVM_USDT, SOL, USDC, USDT
from solana_bot.universe import Universe

log = logging.getLogger("solana_bot.mayan")


def _dest_token(chain: str, src: Token) -> tuple[str, str, int]:
    """(address, symbol, decimals guess)."""
    if src.mint == SOL.mint:
        return EVM_USDC[chain], "USDC", 6
    if src.mint == USDC.mint:
        return EVM_USDC[chain], "USDC", 6
    if src.mint == USDT.mint:
        return EVM_USDT.get(chain, EVM_USDC[chain]), "USDT" if chain in EVM_USDT else "USDC", 6
    return EVM_USDC[chain], "USDC", 6


async def scan_mayan(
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
        if human_in <= 0:
            continue
        for chain in settings.bridge_chains:
            if chain not in EVM_USDC:
                continue
            dest, dest_sym, _ = _dest_token(chain, src)
            tasks.append(_one_leg(http, settings, src, dest, dest_sym, chain, human_in, src_px, usdc_px))
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, list):
            hits.extend(item)
        elif isinstance(item, Exception):
            log.debug("mayan leg failed: %s", item)
    return hits


async def _one_leg(
    http: Http,
    settings: Settings,
    src: Token,
    dest: str,
    dest_sym: str,
    chain: str,
    human_in: float,
    src_px: float,
    usdc_px: float,
) -> list[Quote]:
    out: list[Quote] = []
    q = await _quote(
        http,
        settings,
        from_token=src.mint,
        from_chain="solana",
        to_token=dest,
        to_chain=chain,
        amount_in=human_in,
    )
    hit = _to_hit(
        q,
        settings,
        src,
        dest_sym,
        dest,
        human_in,
        src_px,
        usdc_px,
        "bridge-out",
        from_chain="solana",
        to_chain=chain,
        from_mint=src.mint,
        to_mint=dest,
    )
    if hit:
        out.append(hit)
    rev = await _quote(
        http,
        settings,
        from_token=dest,
        from_chain=chain,
        to_token=src.mint,
        to_chain="solana",
        amount_in=human_in * src_px / usdc_px if dest_sym in {"USDC", "USDT"} else human_in,
    )
    hit = _to_hit(
        rev,
        settings,
        Token(dest_sym, dest, 6, is_stable=True),
        src.symbol,
        src.mint,
        None,
        usdc_px if dest_sym in {"USDC", "USDT"} else src_px,
        src_px,
        "bridge-in",
        from_chain=chain,
        to_chain="solana",
        from_mint=dest,
        to_mint=src.mint,
    )
    if hit:
        out.append(hit)
    return out


async def _quote(
    http: Http,
    settings: Settings,
    *,
    from_token: str,
    from_chain: str,
    to_token: str,
    to_chain: str,
    amount_in: float,
) -> dict | None:
    url = f"{settings.mayan_base}/v3/quote"
    try:
        data = await http.get_json(
            url,
            params={
                "amountIn": f"{amount_in:.8f}",
                "fromToken": from_token,
                "fromChain": from_chain,
                "toToken": to_token,
                "toChain": to_chain,
                "slippageBps": 300,
                "swift": "true",
                "mctp": "true",
                "fastMctp": "true",
                "wormhole": "true",
                "sdkVersion": settings.mayan_sdk_version,
            },
        )
    except Exception as exc:
        log.debug("mayan %s %s→%s: %s", from_chain, from_token[:8], to_chain, exc)
        return None
    quotes = (data or {}).get("quotes") if isinstance(data, dict) else None
    if not quotes:
        return None
    return max(quotes, key=lambda q: float(q.get("expectedAmountOut") or 0))


def _to_hit(
    raw: dict | None,
    settings: Settings,
    src: Token,
    dest_sym: str,
    dest_mint: str,
    human_in: float | None,
    src_px: float,
    dest_px: float,
    kind: str,
    *,
    from_chain: str,
    to_chain: str,
    from_mint: str,
    to_mint: str,
) -> Quote | None:
    if not raw:
        return None
    amount_in = float(raw.get("effectiveAmountIn") or human_in or 0)
    amount_out = float(raw.get("expectedAmountOut") or 0)
    if amount_in <= 0 or amount_out <= 0:
        return None
    in_usd = amount_in * src_px
    out_usd = amount_out * dest_px
    if dest_sym in {"USDC", "USDT"} and dest_px <= 0:
        out_usd = amount_out
    if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
        return None
    from_tok = raw.get("fromToken") or {}
    to_tok = raw.get("toToken") or {}
    src_addr = str(from_tok.get("contract") or from_tok.get("mint") or from_mint)
    dst_addr = str(to_tok.get("contract") or to_tok.get("mint") or to_mint or dest_mint)
    route = str(raw.get("type") or "Mayan")
    return Quote(
        venue="Mayan",
        venue_detail=route,
        pair=f"{src.symbol}/{dest_sym}",
        from_symbol=src.symbol,
        to_symbol=dest_sym,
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
        url="https://swap.mayan.finance/",
    )
