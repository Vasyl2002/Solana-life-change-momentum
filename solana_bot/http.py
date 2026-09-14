from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

log = logging.getLogger("solana_bot.http")

DEFAULT_HEADERS = {
    "User-Agent": "solana-life-change-momentum/1.0",
    "Accept": "application/json",
}


class Http:
    def __init__(self, timeout: float = 20.0, concurrency: int = 8) -> None:
        self._sema = asyncio.Semaphore(concurrency)
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            headers=DEFAULT_HEADERS,
            follow_redirects=True,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        retries: int = 2,
    ) -> Any:
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            try:
                async with self._sema:
                    resp = await self._client.get(url, params=params, headers=headers)
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < retries:
                    await asyncio.sleep(0.6 * (attempt + 1))
                    continue
                if resp.status_code >= 400:
                    snippet = (resp.text or "")[:180].replace("\n", " ")
                    raise httpx.HTTPStatusError(
                        f"{resp.status_code} {url} {snippet}",
                        request=resp.request,
                        response=resp,
                    )
                return resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if attempt < retries:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
                raise
        raise last_exc or RuntimeError("http get failed")

    async def post_json(
        self,
        url: str,
        *,
        json: dict | None = None,
        retries: int = 2,
    ) -> Any:
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            try:
                async with self._sema:
                    resp = await self._client.post(url, json=json)
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < retries:
                    await asyncio.sleep(0.6 * (attempt + 1))
                    continue
                if resp.status_code >= 400:
                    snippet = (resp.text or "")[:180].replace("\n", " ")
                    raise httpx.HTTPStatusError(
                        f"{resp.status_code} {url} {snippet}",
                        request=resp.request,
                        response=resp,
                    )
                return resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if attempt < retries:
                    await asyncio.sleep(0.4 * (attempt + 1))
                    continue
                raise
        raise last_exc or RuntimeError("http post failed")
