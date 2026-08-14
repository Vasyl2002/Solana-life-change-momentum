from solana_bot.telegram import format_quote
from solana_bot.models import Quote
from solana_bot.tokens import USDC, USDT


def test_alert_mentions_edge_and_pair():
    q = Quote(
        venue="Jupiter",
        venue_detail="Meteora DLMM",
        pair="USDT/USDC",
        from_symbol="USDT",
        to_symbol="USDC",
        from_mint=USDT.mint,
        to_mint=USDC.mint,
        amount_in=75.0,
        amount_out=140.0,
        in_usd=75.0,
        out_usd=140.0,
        edge=140 / 75 - 1,
        quote_kind="swap",
        url="https://jup.ag/swap/x-y",
    )
    text = format_quote(q)
    assert "+86.7%" in text or "+86.6%" in text
    assert "USDT" in text and "USDC" in text
    assert "спам" not in text.lower()
