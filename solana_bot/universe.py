from __future__ import annotations

import logging
from dataclasses import dataclass, field

from solana_bot.config import Settings
from solana_bot.http import Http
from solana_bot.models import Token
from solana_bot.oracles import Oracles
from solana_bot.tokens import (
    CORE_STABLE_MINTS,
    FALLBACK_TOP,
    KNOWN_MINTS,
    SOL,
    STABLES,
    USDC,
    USDT,
)

log = logging.getLogger("solana_bot.universe")


@dataclass(slots=True)
class Universe:
    top: list[Token] = field(default_factory=list)
    stables: list[Token] = field(default_factory=list)
    watch: list[Token] = field(default_factory=list)

    def get(self, mint: str) -> Token | None:
        for t in self.watch:
            if t.mint == mint:
                return t
        return None


async def build_universe(http: Http, settings: Settings, oracles: Oracles) -> Universe:
    stables = list(STABLES)
    top = await _top5(http, settings, oracles)
    watch: dict[str, Token] = {}
    for t in [*top, *stables, SOL, USDC, USDT]:
        watch[t.mint] = t
    uni = Universe(top=top, stables=stables, watch=list(watch.values()))
    log.info(
        "universe top5=%s stables=%s watch=%s",
        [t.symbol for t in top],
        [t.symbol for t in stables],
        [t.symbol for t in uni.watch],
    )
    return uni


async def _top5(http: Http, settings: Settings, oracles: Oracles) -> list[Token]:
    ranked: list[tuple[float, Token]] = []
    try:
        url = f"{settings.coingecko_base}/coins/markets"
        data = await http.get_json(
            url,
            params={
                "vs_currency": "usd",
                "category": "solana-ecosystem",
                "order": "market_cap_desc",
                "per_page": 25,
                "page": 1,
            },
        )
        if isinstance(data, list):
            for row in data:
                cid = str(row.get("id") or "")
                token = KNOWN_MINTS.get(cid)
                if token is None:
                    continue
                mc = float(row.get("market_cap") or 0)
                ranked.append((mc, token))
    except Exception as exc:
        log.warning("coingecko markets failed, using fallback top5: %s", exc)

    if not ranked:
        ranked = [(float(10_000 - i), t) for i, t in enumerate(FALLBACK_TOP)]

    # Liquidity filter: global-cap ghosts like thin wrapped LINK stay out.
    picked: list[Token] = []
    seen: set[str] = set()
    for _, token in ranked:
        if token.mint in seen:
            continue
        liq = oracles.liq(token.mint)
        if token.mint != SOL.mint and liq < settings.min_top5_liquidity_usd:
            log.info("skip %s for top5, solana liq $%.0f", token.symbol, liq)
            continue
        seen.add(token.mint)
        picked.append(token)
        if len(picked) >= settings.top_n:
            break

    if len(picked) < settings.top_n:
        for token in FALLBACK_TOP:
            if token.mint in seen:
                continue
            picked.append(token)
            seen.add(token.mint)
            if len(picked) >= settings.top_n:
                break
    return picked[: settings.top_n]


def quote_pairs(uni: Universe) -> list[tuple[Token, Token]]:
    """High-signal pairs only: top5 mesh + every stable vs SOL/USDC/USDT + core stables mesh."""
    pairs: list[tuple[Token, Token]] = []
    seen: set[tuple[str, str]] = set()

    def add(a: Token, b: Token) -> None:
        if a.mint == b.mint:
            return
        key = (a.mint, b.mint)
        if key in seen:
            return
        seen.add(key)
        pairs.append((a, b))

    for a in uni.top:
        for b in uni.top:
            add(a, b)
            add(b, a)

    bases = [t for t in uni.watch if t.mint in {SOL.mint, USDC.mint, USDT.mint}]
    for stable in uni.stables:
        for base in bases:
            add(stable, base)
            add(base, stable)

    core = [t for t in uni.stables if t.mint in CORE_STABLE_MINTS]
    for a in core:
        for b in core:
            add(a, b)
    return pairs
