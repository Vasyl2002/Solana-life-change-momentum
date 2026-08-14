from __future__ import annotations

import logging
from dataclasses import dataclass

from solana_bot.config import Settings
from solana_bot.http import Http
from solana_bot.models import Token
from solana_bot.tokens import SOL_MINT

log = logging.getLogger("solana_bot.oracles")


@dataclass(slots=True)
class Price:
    usd: float
    liquidity: float = 0.0
    source: str = ""


class Oracles:
    def __init__(self, http: Http, settings: Settings) -> None:
        self.http = http
        self.settings = settings
        self.prices: dict[str, Price] = {}

    def usd(self, mint: str) -> float | None:
        p = self.prices.get(mint)
        return p.usd if p and p.usd > 0 else None

    def sol_usd(self) -> float:
        return self.usd(SOL_MINT) or 0.0

    def liq(self, mint: str) -> float:
        p = self.prices.get(mint)
        return p.liquidity if p else 0.0

    def value(self, token: Token, amount: float) -> float | None:
        px = self.usd(token.mint)
        if px is None:
            return None
        return amount * px

    async def refresh(self, tokens: list[Token]) -> None:
        mints = list(dict.fromkeys(t.mint for t in tokens))
        await self._jupiter(mints)
        missing = [t for t in tokens if t.mint not in self.prices]
        if missing:
            await self._coingecko(missing)
        if SOL_MINT not in self.prices:
            log.warning("no SOL oracle price")

    async def _jupiter(self, mints: list[str]) -> None:
        base = self.settings.jupiter_base
        headers = {}
        if self.settings.jupiter_api_key:
            headers["x-api-key"] = self.settings.jupiter_api_key
        for i in range(0, len(mints), 50):
            chunk = mints[i : i + 50]
            url = f"{base}/price/v3"
            try:
                data = await self.http.get_json(url, params={"ids": ",".join(chunk)}, headers=headers or None)
            except Exception as exc:
                log.warning("jupiter price failed: %s", exc)
                continue
            if not isinstance(data, dict):
                continue
            for mint, row in data.items():
                if not isinstance(row, dict):
                    continue
                usd = float(row.get("usdPrice") or 0)
                if usd <= 0:
                    continue
                self.prices[mint] = Price(
                    usd=usd,
                    liquidity=float(row.get("liquidity") or 0),
                    source="jupiter",
                )

    async def _coingecko(self, tokens: list[Token]) -> None:
        ids = [t.coingecko_id for t in tokens if t.coingecko_id]
        if not ids:
            return
        url = f"{self.settings.coingecko_base}/simple/price"
        try:
            data = await self.http.get_json(url, params={"ids": ",".join(ids), "vs_currencies": "usd"})
        except Exception as exc:
            log.warning("coingecko price failed: %s", exc)
            return
        if not isinstance(data, dict):
            return
        by_id = {t.coingecko_id: t for t in tokens if t.coingecko_id}
        for cid, row in data.items():
            token = by_id.get(cid)
            if not token or not isinstance(row, dict):
                continue
            usd = float(row.get("usd") or 0)
            if usd <= 0 or token.mint in self.prices:
                continue
            self.prices[token.mint] = Price(usd=usd, liquidity=0.0, source="coingecko")
