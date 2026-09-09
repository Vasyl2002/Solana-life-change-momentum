from __future__ import annotations

import asyncio
import logging

from solana_bot.config import Settings
from solana_bot.edge import edge, is_fat_hit, raw_amount, size_for_sol
from solana_bot.http import Http
from solana_bot.links import debridge_url, fair_px
from solana_bot.models import Quote
from solana_bot.oracles import Oracles
from solana_bot.tokens import (
    BRIDGE_SOLANA,
    CHAIN_IDS,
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


def executable_out_human(dst: dict) -> float:
    """Use only the fillable recommended size, never maxTheoretical / marketing USD."""
    if not isinstance(dst, dict):
        return 0.0
    rec = dst.get("recommendedAmount")
    if rec in (None, "", "0"):
        return 0.0
    try:
        decimals = int(dst.get("decimals") or 0)
        return float(rec) / (10 ** decimals if decimals else 1)
    except (TypeError, ValueError):
        return 0.0


async def scan_debridge(
    http: Http,
    settings: Settings,
    oracles: Oracles,
    uni: Universe,
) -> list[Quote]:
    if not settings.bridge_quotes_enabled:
        log.debug("deBridge skipped: set SOLANA_WALLET_ADDRESS and EVM_RECIPIENT_ADDRESS")
        return []
    hits: list[Quote] = []
    sol_usd = oracles.sol_usd()
    if sol_usd <= 0:
        return hits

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
            tasks.append(
                _outbound(
                    http,
                    settings,
                    oracles,
                    src.symbol,
                    src.mint,
                    dest,
                    dest_sym,
                    chain,
                    str(raw_in),
                )
            )
    results = await asyncio.gather(*tasks, return_exceptions=True)
    for item in results:
        if isinstance(item, Quote):
            hits.append(item)
        elif isinstance(item, Exception):
            log.debug("debridge leg failed: %s", item)
    return hits


async def _outbound(
    http: Http,
    settings: Settings,
    oracles: Oracles,
    src_symbol: str,
    src_mint: str,
    dest: str,
    dest_sym: str,
    chain: str,
    raw_in: str,
) -> Quote | None:
    data = await _create_tx(
        http,
        settings,
        src_chain=CHAIN_IDS["solana"]["debridge"],
        src_token=src_mint,
        src_amount=raw_in,
        dst_chain=CHAIN_IDS[chain]["debridge"],
        dst_token=dest,
        dst_recipient=settings.evm_recipient_address,
    )
    return _from_estimation(
        data,
        settings,
        oracles,
        src_symbol,
        dest_sym,
        src_mint,
        dest,
        to_chain=chain,
    )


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
                "prependOperatingExpense": "true",
            },
        )
    except Exception as exc:
        log.debug("debridge %s→%s: %s", src_chain, dst_chain, exc)
        return None


def _from_estimation(
    data: dict | None,
    settings: Settings,
    oracles: Oracles,
    from_sym: str,
    to_sym: str,
    from_mint: str,
    to_mint: str,
    *,
    to_chain: str,
) -> Quote | None:
    if not isinstance(data, dict):
        return None
    est = data.get("estimation") or {}
    src = est.get("srcChainTokenIn") or {}
    dst = est.get("dstChainTokenOut") or {}
    try:
        amount_in = float(src.get("amount") or 0) / (10 ** int(src.get("decimals") or 0) or 1)
    except (TypeError, ValueError):
        return None
    amount_out = executable_out_human(dst)
    if amount_in <= 0 or amount_out <= 0:
        return None
    in_px = fair_px(oracles, from_mint, from_sym)
    out_px = fair_px(oracles, to_mint, to_sym)
    if not in_px or not out_px:
        return None
    in_usd = amount_in * in_px
    out_usd = amount_out * out_px
    if not is_fat_hit(in_usd, out_usd, settings.min_edge, settings.min_out_usd):
        return None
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
        quote_kind="bridge-out",
        from_chain="solana",
        to_chain=to_chain,
        url=debridge_url("solana", to_chain, src_addr, dst_addr),
    )
