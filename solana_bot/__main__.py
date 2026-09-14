from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time
from datetime import datetime

from solana_bot.config import get_settings
from solana_bot.heartbeat import load_tz, should_send_daily
from solana_bot.http import Http
from solana_bot.scanner import run_scan
from solana_bot.state import AlertState
from solana_bot.telegram import Telegram

log = logging.getLogger("solana_bot")


def _setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


async def _maybe_startup(settings, telegram: Telegram, state: AlertState) -> None:
    if not settings.startup_alert or state.did_startup():
        return
    text = (
        "Solana mispricing bot online.\n"
        f"Порог: +{settings.min_edge * 100:.0f}% к 1 SOL\n"
        "Вселенная: топ-5 по капе на Solana + стейблы\n"
        "Площадки: Jupiter (все DEX), Allbridge Core, Mayan, deBridge, Li.Fi\n"
        "Спама не будет — пишу только если дыра реально жирная."
    )
    if await telegram.send(text):
        state.mark_startup()


async def _maybe_heartbeat(settings, telegram: Telegram, state: AlertState) -> None:
    hour = settings.heartbeat_hour
    if hour < 0:
        return
    now = datetime.now(load_tz(settings.timezone))
    if not should_send_daily(now, state.last_heartbeat_day(), hour):
        return
    text = (
        "✅ Бот работает, всё в порядке.\n"
        f"Скан идёт. Порог +{settings.min_edge * 100:.0f}% к 1 SOL.\n"
        "Если появится жирная дыра — сразу напишу. Тишина = дыр нет."
    )
    if await telegram.send(text):
        state.mark_heartbeat_day(now.date().isoformat())


async def amain(once: bool) -> None:
    settings = get_settings()
    _setup_logging(settings.log_level)
    http = Http()
    telegram = Telegram(http, settings)
    state = AlertState(settings.state_path)
    try:
        await _maybe_startup(settings, telegram, state)
        while True:
            started = time.time()
            try:
                stats = await run_scan(http, settings, telegram, state)
                log.info(
                    "scan done hits=%s sent=%s venues_ok=%s venues_fail=%s errors=%s",
                    stats.hits,
                    stats.sent,
                    stats.venues_ok,
                    stats.venues_fail,
                    stats.errors[:3],
                )
            except Exception:
                log.exception("scan crashed")
            await _maybe_heartbeat(settings, telegram, state)
            if once:
                return
            delay = max(5, settings.interval - (time.time() - started))
            await asyncio.sleep(delay)
    finally:
        await http.aclose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Solana +20% mispricing bot")
    parser.add_argument("--once", action="store_true", help="one scan then exit")
    args = parser.parse_args()
    asyncio.run(amain(once=args.once))


if __name__ == "__main__":
    main()
