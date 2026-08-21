from __future__ import annotations

import html
import logging

from solana_bot.config import Settings
from solana_bot.http import Http
from solana_bot.models import Quote

log = logging.getLogger("solana_bot.telegram")

_CHAIN_LABELS = {
    "solana": "Solana",
    "sol": "Solana",
    "ethereum": "Ethereum",
    "eth": "Ethereum",
    "base": "Base",
    "bas": "Base",
    "arbitrum": "Arbitrum",
    "arb": "Arbitrum",
    "bsc": "BNB Chain",
    "bnb": "BNB Chain",
    "polygon": "Polygon",
    "pol": "Polygon",
    "matic": "Polygon",
    "avalanche": "Avalanche",
    "ava": "Avalanche",
    "avax": "Avalanche",
    "optimism": "Optimism",
    "opt": "Optimism",
    "op": "Optimism",
    "celo": "Celo",
    "cel": "Celo",
    "tron": "Tron",
    "trx": "Tron",
    "sui": "Sui",
    "stellar": "Stellar",
    "stlr": "Stellar",
}


def chain_label(chain: str) -> str:
    raw = (chain or "").strip()
    if not raw:
        return "unknown"
    return _CHAIN_LABELS.get(raw.lower(), raw)


def explorer_token_url(chain: str, contract: str) -> str:
    if not contract:
        return ""
    name = chain_label(chain)
    if name == "Solana":
        return f"https://solscan.io/token/{contract}"
    if name == "Ethereum":
        return f"https://etherscan.io/token/{contract}"
    if name == "Base":
        return f"https://basescan.org/token/{contract}"
    if name == "Arbitrum":
        return f"https://arbiscan.io/token/{contract}"
    if name == "BNB Chain":
        return f"https://bscscan.com/token/{contract}"
    if name == "Polygon":
        return f"https://polygonscan.com/token/{contract}"
    if name == "Optimism":
        return f"https://optimistic.etherscan.io/token/{contract}"
    if name == "Avalanche":
        return f"https://snowtrace.io/token/{contract}"
    return ""


def format_quote(q: Quote) -> str:
    edge = q.edge_pct
    is_bridge = q.quote_kind.startswith("bridge")
    from_chain = chain_label(q.from_chain)
    to_chain = chain_label(q.to_chain)
    kind = "бридж" if is_bridge else "свап"

    if is_bridge:
        route = f"Бридж: {from_chain} → {to_chain}"
    elif from_chain == to_chain:
        route = f"Свап на {from_chain}"
    else:
        route = f"Свап: {from_chain} → {to_chain}"

    from_exp = explorer_token_url(q.from_chain, q.from_mint)
    to_exp = explorer_token_url(q.to_chain, q.to_mint)

    lines = [
        f"🚨 <b>SOLANA MISPRICING +{edge:.1f}%</b>",
        "",
        f"<b>{html.escape(route)}</b>",
        f"Площадка: {html.escape(q.venue)}"
        + (f" / {html.escape(q.venue_detail)}" if q.venue_detail else ""),
        f"Тип: {kind}",
        "",
        f"<b>Откуда:</b> {html.escape(q.from_symbol)} · {html.escape(from_chain)}",
        f"Контракт: <code>{html.escape(q.from_mint)}</code>",
        "",
        f"<b>Куда:</b> {html.escape(q.to_symbol)} · {html.escape(to_chain)}",
        f"Контракт: <code>{html.escape(q.to_mint)}</code>",
        "",
        f"Отдаёшь: {q.amount_in:.6g} {html.escape(q.from_symbol)} (~${q.in_usd:,.2f})",
        f"Получаешь: {q.amount_out:.6g} {html.escape(q.to_symbol)} (~${q.out_usd:,.2f})",
        f"Дыра vs oracle: <b>+{edge:.1f}%</b>",
        "Размер котировки: ~1 SOL",
    ]
    links = [u for u in (q.url, from_exp, to_exp) if u]
    if links:
        lines.append("")
        lines.extend(html.escape(u) for u in links)
    return "\n".join(lines)


class Telegram:
    def __init__(self, http: Http, settings: Settings) -> None:
        self.http = http
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(self.settings.telegram_bot_token and self.settings.telegram_chat_id)

    async def send(self, text: str) -> bool:
        log.info("alert:\n%s", text.replace("<b>", "").replace("</b>", "").replace("<code>", "").replace("</code>", ""))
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
