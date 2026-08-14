from __future__ import annotations

import html
import logging

from solana_bot.config import Settings
from solana_bot.http import Http
from solana_bot.models import Quote

log = logging.getLogger("solana_bot.telegram")


def format_quote(q: Quote) -> str:
    edge = q.edge_pct
    kind = "бридж" if q.quote_kind.startswith("bridge") else "свап"
    return (
        f"🚨 <b>SOLANA MISPRICING +{edge:.1f}%</b>\n"
        f"\n"
        f"<b>{html.escape(q.from_symbol)} → {html.escape(q.to_symbol)}</b>\n"
        f"Площадка: {html.escape(q.venue)} / {html.escape(q.venue_detail)}\n"
        f"Тип: {kind}\n"
        f"\n"
        f"Отдаёшь: {q.amount_in:.6g} {html.escape(q.from_symbol)} (~${q.in_usd:,.2f})\n"
        f"Получаешь: {q.amount_out:.6g} {html.escape(q.to_symbol)} (~${q.out_usd:,.2f})\n"
        f"Дыра vs oracle: <b>+{edge:.1f}%</b>\n"
        f"Размер котировки: ~1 SOL\n"
        + (f"\n{html.escape(q.url)}" if q.url else "")
    )


class Telegram:
    def __init__(self, http: Http, settings: Settings) -> None:
        self.http = http
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(self.settings.telegram_bot_token and self.settings.telegram_chat_id)

    async def send(self, text: str) -> bool:
        log.info("alert:\n%s", text.replace("<b>", "").replace("</b>", ""))
        if not self.enabled:
            log.info("telegram disabled (no token/chat), logged only")
            return True
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        try:
            await self.http.post_json(
                url,
                json={
                    "chat_id": self.settings.telegram_chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            return True
        except Exception as exc:
            log.error("telegram send failed: %s", exc)
            return False
