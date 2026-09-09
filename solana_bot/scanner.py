from __future__ import annotations

import asyncio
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


async def _scan_venues(
    http: Http, settings: Settings, oracles: Oracles, uni: Universe, stats: ScanStats
) -> list[Quote]:
    """Collect a full fresh set of venue quotes, tolerating one API failing."""
    results = await asyncio.gather(
        *[fn(http, settings, oracles, uni) for _, fn in VENUES], return_exceptions=True
    )
    hits: list[Quote] = []
    for (name, _), item in zip(VENUES, results):
        if isinstance(item, Exception):
            stats.venues_fail += 1
            stats.errors.append(f"{name}: {item}")
            log.warning("%s failed: %s", name, item)
        else:
            stats.venues_ok += 1
            stats.quotes += 1
            hits.extend(item)
            log.info("%s: %s fat hits", name, len(item))
    return hits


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

    all_hits = await _scan_venues(http, settings, oracles, uni, stats)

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
        # The first observation stays local: transient API values must not
        # become Telegram messages.
        if not state.observe_candidate(
            key,
            best.edge_pct,
            min_edge_pct=settings.min_edge * 100,
            required=settings.candidate_confirmations,
            max_age_sec=settings.candidate_max_age,
        ):
            log.info("silent candidate %s +%.1f%%", key, best.edge_pct)
            continue

        # The persisted candidate must survive another complete set of live
        # quotes immediately before the final alert.
        if settings.confirmation_delay:
            await asyncio.sleep(settings.confirmation_delay)
        confirmed_hits = await _scan_venues(http, settings, oracles, uni, ScanStats())
        confirmed = [q for q in confirmed_hits if q.opportunity_key == key and q.edge >= settings.min_edge]
        if not confirmed:
            log.info("candidate lost final confirmation %s", key)
            continue
        confirmed.sort(key=lambda q: q.edge, reverse=True)
        ok = await telegram.send(format_opportunity(confirmed))
        if ok:
            state.mark(key, confirmed[0].edge_pct)
            state.clear_candidate(key)
            stats.sent += 1
    return stats
