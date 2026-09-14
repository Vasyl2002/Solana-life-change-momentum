from __future__ import annotations

import asyncio
import logging

from solana_bot.config import Settings
from solana_bot.edge import edge, human_amount, is_fat_hit, raw_amount, size_for_sol
from solana_bot.http import Http
from solana_bot.models import Quote, Token
from solana_bot.oracles import Oracles
from solana_bot.universe import Universe, quote_pairs

log = logging.getLogger("solana_bot.jupiter")


async def scan_jupiter(
    http: Http,
    settings: Settings,
    oracles: Oracles,
    uni: Universe,
) -> list[Quote]:
    hits: list[Quote] = []
    headers = {}
    if settings.jupiter_api_key:
        headers["x-api-key"] = settings.jupiter_api_key
    sol_usd = oracles.sol_usd()
    if sol_usd <= 0:
        return hits

    pairs = quote_pairs(uni)
    results = await asyncio.gather(
        *[_quote_pair(http, settings, oracles, src, dst, sol_usd, headers) for src, dst in pairs],
        return_exceptions=True,
    )
    for item in results:
        if isinstance(item, Quote):
            hits.append(item)
        elif isinstance(item, Exception):
            log.debug("jupiter pair failed: %s", item)
    return hits


async def _quote_pair(
    http: Http,
    settings: Settings,
    oracles: Oracles,
    src: Token,
    dst: Token,
    sol_usd: float,
    headers: dict[str, str],
) -> Quote | None:
    src_px = oracles.usd(src.mint)
    dst_px = oracles.usd(dst.mint)
    if not src_px or not dst_px:
        return None
    if oracles.liq(src.mint) and oracles.liq(src.mint) < settings.min_quote_liquidity_usd:
        return None
    if oracles.liq(dst.mint) and oracles.liq(dst.mint) < settings.min_quote_liquidity_usd:
        return None

    human_in = size_for_sol(sol_usd, src_px, settings.quote_sol_amount)
    raw_in = raw_amount(human_in, src.decimals)
    if raw_in <= 0:
        return None
    url = f"{settings.jupiter_base}/swap/v1/quote"
    try:
        data = await http.get_json(
            url,
            params={
                "inputMint": src.mint,
                "outputMint": dst.mint,
                "amount": raw_in,
                "slippageBps": 50,
                "restrictIntermediateTokens": "true",
            },
            headers=headers or None,
        )
    except Exception as exc:
        log.debug("jupiter %s->%s: %s", src.symbol, dst.symbol, exc)
        return None
    if not isinstance(data, dict) or not data.get("outAmount"):
        return None

    amount_in = human_amount(data.get("inAmount") or raw_in, src.decimals)
    amount_out = human_amount(data["outAmount"], dst.decimals)
    in_usd = amount_in * src_px
    out_usd = amount_out * dst_px
    if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
        return None

    hops = []
    for step in data.get("routePlan") or []:
        label = (step.get("swapInfo") or {}).get("label")
        if label:
            hops.append(str(label))
    detail = " → ".join(hops) if hops else "aggregated"
    return Quote(
        venue="Jupiter",
        venue_detail=detail,
        pair=f"{src.symbol}/{dst.symbol}",
        from_symbol=src.symbol,
        to_symbol=dst.symbol,
        from_mint=src.mint,
        to_mint=dst.mint,
        amount_in=amount_in,
        amount_out=amount_out,
        in_usd=in_usd,
        out_usd=out_usd,
        edge=edge(in_usd, out_usd),
        quote_kind="swap",
        from_chain="solana",
        to_chain="solana",
        url=f"https://jup.ag/swap/{src.mint}-{dst.mint}",
        extra={"priceImpactPct": data.get("priceImpactPct")},
    )
