from __future__ import annotations

import logging
from typing import Awaitable, Callable

from solana_bot.config import Settings
from solana_bot.http import Http
from solana_bot.links import from_solana
from solana_bot.models import Quote, ScanStats
from solana_bot.oracles import Oracles
from solana_bot.state import AlertState
from solana_bot.telegram import Telegram, format_opportunity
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
    outbound = [q for q in all_hits if from_solana(q.from_chain) and q.edge >= settings.min_edge]
    stats.hits = len(outbound)

    grouped: dict[str, list[Quote]] = {}
    for q in outbound:
        grouped.setdefault(q.opportunity_key, []).append(q)

    for key, quotes in grouped.items():
        quotes.sort(key=lambda q: q.edge, reverse=True)
        best = quotes[0]
        if not state.should_alert(key, best.edge_pct, settings.cooldown, settings.edge_improve_pp):
            log.info("suppress duplicate %s +%.1f%% (%s venues)", key, best.edge_pct, len(quotes))
            continue
        ok = await telegram.send(format_opportunity(quotes))
        if ok:
            state.mark(key, best.edge_pct)
            stats.sent += 1
    return stats
