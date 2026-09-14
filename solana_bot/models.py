from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Token:
    symbol: str
    mint: str
    decimals: int
    coingecko_id: str | None = None
    is_stable: bool = False
    peg_usd: float | None = 1.0


@dataclass(frozen=True, slots=True)
class Quote:
    venue: str
    venue_detail: str
    pair: str
    from_symbol: str
    to_symbol: str
    from_mint: str
    to_mint: str
    amount_in: float
    amount_out: float
    in_usd: float
    out_usd: float
    edge: float
    quote_kind: str
    from_chain: str = "solana"
    to_chain: str = "solana"
    url: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def edge_pct(self) -> float:
        return self.edge * 100.0

    @property
    def opportunity_key(self) -> str:
        from solana_bot.links import opportunity_key as _key

        return _key(self.from_chain, self.from_mint, self.to_chain, self.to_mint)

    @property
    def dedupe_key(self) -> str:
        return self.opportunity_key


@dataclass(slots=True)
class ScanStats:
    quotes: int = 0
    venues_ok: int = 0
    venues_fail: int = 0
    hits: int = 0
    sent: int = 0
    errors: list[str] = field(default_factory=list)
