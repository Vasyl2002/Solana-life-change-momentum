from solana_bot.telegram import format_quote
from solana_bot.models import Quote
from solana_bot.tokens import USDC, USDT, EVM_USDT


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
        from_chain="solana",
        to_chain="solana",
        url="https://jup.ag/swap/x-y",
    )
    text = format_quote(q)
    assert "+86.7%" in text or "+86.6%" in text
    assert "USDT" in text and "USDC" in text
    assert "Solana" in text
    assert USDT.mint in text
    assert USDC.mint in text
    assert "спам" not in text.lower()


def test_bridge_alert_shows_from_to_chains_and_contracts():
    q = Quote(
        venue="deBridge",
        venue_detail="DLN",
        pair="USDT/USDT",
        from_symbol="USDT",
        to_symbol="USDT",
        from_mint=EVM_USDT["ethereum"],
        to_mint=USDT.mint,
        amount_in=90.76,
        amount_out=109.14,
        in_usd=90.74,
        out_usd=109.10,
        edge=0.202,
        quote_kind="bridge-in",
        from_chain="ethereum",
        to_chain="solana",
        url="https://app.debridge.finance/",
    )
    text = format_quote(q)
    assert "Бридж: Ethereum → Solana" in text
    assert "Откуда:" in text and "Куда:" in text
    assert "Ethereum" in text and "Solana" in text
    assert EVM_USDT["ethereum"] in text
    assert USDT.mint in text
    assert "etherscan.io/token/" in text
    assert "solscan.io/token/" in text
    assert "USDT → USDT" not in text.split("Бридж")[0]
