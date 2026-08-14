from __future__ import annotations

import logging
from typing import Awaitable, Callable

from solana_bot.config import Settings
from solana_bot.http import Http
from solana_bot.models import Quote, ScanStats
from solana_bot.oracles import Oracles
from solana_bot.state import AlertState
from solana_bot.telegram import Telegram, format_quote
from solana_bot.universe import Universe, build_universe
from solana_bot.venues.allbridge import scan_allbridge
from solana_bot.venues.debridge import scan_debridge
from solana_bot.venues.jupiter import scan_jupiter
from solana_bot.venues.lifi import scan_lifi
from solana_bot.venues.mayan import scan_mayan

log = logging.getLogger("solana_bot.scanner")

VenueFn = Callable[[Http, Settings, Oracles, Universe], Awaitable[list[Quote]]]

VENUES: list[tuple[str, VenueFn]] = [
    ("Jupiter", scan_jupiter),
    ("Allbridge Core", scan_allbridge),
    ("Mayan", scan_mayan),
    ("deBridge", scan_debridge),
    ("Li.Fi", scan_lifi),
]


async def run_scan(
    http: Http,
    settings: Settings,
    telegram: Telegram,
    state: AlertState,
) -> ScanStats:
    stats = ScanStats()
    oracles = Oracles(http, settings)
    # Prices for stables + known top names first so universe liquidity filter works.
    from solana_bot.tokens import FALLBACK_TOP, KNOWN_MINTS, STABLES

    seed = list({t.mint: t for t in [*STABLES, *FALLBACK_TOP, *KNOWN_MINTS.values()]}.values())
    await oracles.refresh(seed)
    uni = await build_universe(http, settings, oracles)
    await oracles.refresh(uni.watch)

    all_hits: list[Quote] = []
    for name, fn in VENUES:
        try:
            hits = await fn(http, settings, oracles, uni)
            stats.venues_ok += 1
            stats.quotes += 1
            all_hits.extend(hits)
            log.info("%s: %s fat hits", name, len(hits))
        except Exception as exc:
            stats.venues_fail += 1
            stats.errors.append(f"{name}: {exc}")
            log.warning("%s failed: %s", name, exc)

    all_hits.sort(key=lambda q: q.edge, reverse=True)
    stats.hits = len(all_hits)

    for q in all_hits:
        if q.edge < settings.min_edge:
            continue
        if not state.should_alert(q.dedupe_key, q.edge_pct, settings.cooldown, settings.edge_improve_pp):
            log.info("suppress duplicate %s +%.1f%%", q.dedupe_key, q.edge_pct)
            continue
        ok = await telegram.send(format_quote(q))
        if ok:
            state.mark(q.dedupe_key, q.edge_pct)
            stats.sent += 1
    return stats
