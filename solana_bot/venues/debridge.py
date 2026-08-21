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

log = logging.getLogger("solana_bot.debridge")


def _dest(chain: str, src_mint: str) -> tuple[str, str]:
    if src_mint == USDT.mint:
        return EVM_USDT.get(chain, EVM_USDC[chain]), "USDT" if chain in EVM_USDT else "USDC"
    return EVM_USDC[chain], "USDC"


async def scan_debridge(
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
            log.debug("debridge leg failed: %s", item)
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
    q = await _create_tx(
        http,
        settings,
        src_chain=CHAIN_IDS["solana"]["debridge"],
        src_token=src_mint,
        src_amount=raw_in,
        dst_chain=CHAIN_IDS[chain]["debridge"],
        dst_token=dest,
        dst_recipient=DUMMY_EVM,
    )
    hit = _from_estimation(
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
    q2 = await _create_tx(
        http,
        settings,
        src_chain=CHAIN_IDS[chain]["debridge"],
        src_token=dest,
        src_amount=dest_raw,
        dst_chain=CHAIN_IDS["solana"]["debridge"],
        dst_token=src_mint,
        dst_recipient=DUMMY_SOL,
    )
    hit = _from_estimation(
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


async def _create_tx(
    http: Http,
    settings: Settings,
    *,
    src_chain: int,
    src_token: str,
    src_amount: str,
    dst_chain: int,
    dst_token: str,
    dst_recipient: str,
) -> dict | None:
    url = f"{settings.debridge_base}/v1.0/dln/order/create-tx"
    try:
        return await http.get_json(
            url,
            params={
                "srcChainId": src_chain,
                "srcChainTokenIn": src_token,
                "srcChainTokenInAmount": src_amount,
                "dstChainId": dst_chain,
                "dstChainTokenOut": dst_token,
                "dstChainTokenOutAmount": "auto",
                "dstChainTokenOutRecipient": dst_recipient,
                "prependOperatingExpense": "false",
            },
        )
    except Exception as exc:
        log.debug("debridge %s→%s: %s", src_chain, dst_chain, exc)
        return None


def _from_estimation(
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
    if not isinstance(data, dict):
        return None
    est = data.get("estimation") or {}
    src = est.get("srcChainTokenIn") or {}
    dst = est.get("dstChainTokenOut") or {}
    in_usd = float(src.get("approximateUsdValue") or 0)
    out_usd = float(dst.get("recommendedApproximateUsdValue") or dst.get("approximateUsdValue") or 0)
    if in_usd <= 0 or out_usd <= 0:
        return None
    if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
        return None
    amount_in = float(src.get("amount") or 0) / (10 ** int(src.get("decimals") or 0) or 1)
    amount_out = float(dst.get("recommendedAmount") or dst.get("amount") or 0) / (
        10 ** int(dst.get("decimals") or 0) or 1
    )
    src_addr = str(src.get("address") or from_mint)
    dst_addr = str(dst.get("address") or to_mint)
    return Quote(
        venue="deBridge",
        venue_detail="DLN",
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
        url="https://app.debridge.finance/",
    )
