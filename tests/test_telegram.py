from solana_bot.telegram import format_opportunity, format_quote
from solana_bot.models import Quote
from solana_bot.tokens import USDC, USDT, EVM_USDT


def _swap() -> Quote:
    return Quote(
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


def test_alert_mentions_edge_and_pair():
    text = format_quote(_swap())
    assert "+86.7%" in text or "+86.6%" in text
    assert "USDT" in text and "USDC" in text
    assert "Solana" in text
    assert USDT.mint in text
    assert USDC.mint in text
    assert "спам" not in text.lower()


def test_bridge_alert_is_from_solana_with_contracts():
    q = Quote(
        venue="deBridge",
        venue_detail="DLN",
        pair="USDT/USDT",
        from_symbol="USDT",
        to_symbol="USDT",
        from_mint=USDT.mint,
        to_mint=EVM_USDT["ethereum"],
        amount_in=90.76,
        amount_out=109.14,
        in_usd=90.74,
        out_usd=109.10,
        edge=0.202,
        quote_kind="bridge-out",
        from_chain="solana",
        to_chain="ethereum",
        url="https://app.debridge.finance/deswap?inputChain=7565164&outputChain=1",
    )
    text = format_quote(q)
    assert "Solana → Ethereum" in text
    assert "Откуда:" in text and "Куда:" in text
    assert USDT.mint in text
    assert EVM_USDT["ethereum"] in text
    assert "solscan.io/token/" in text
    assert "etherscan.io/token/" in text


def test_one_alert_lists_every_venue():
    a = Quote(
        venue="Mayan",
        venue_detail="SWIFT",
        pair="USDT/USDT",
        from_symbol="USDT",
        to_symbol="USDT",
        from_mint=USDT.mint,
        to_mint=EVM_USDT["ethereum"],
        amount_in=90.0,
        amount_out=112.0,
        in_usd=90.0,
        out_usd=112.0,
        edge=112 / 90 - 1,
        quote_kind="bridge-out",
        from_chain="solana",
        to_chain="ethereum",
        url="https://swap.mayan.finance/swap?fromChain=solana",
    )
    b = Quote(
        venue="Li.Fi",
        venue_detail="stargate",
        pair="USDT/USDT",
        from_symbol="USDT",
        to_symbol="USDT",
        from_mint=USDT.mint,
        to_mint=EVM_USDT["ethereum"],
        amount_in=90.0,
        amount_out=110.0,
        in_usd=90.0,
        out_usd=110.0,
        edge=110 / 90 - 1,
        quote_kind="bridge-out",
        from_chain="solana",
        to_chain="ethereum",
        url="https://jumper.exchange/swap?fromChain=1151111081099710",
    )
    text = format_opportunity([a, b])
    assert "Mayan" in text and "Li.Fi" in text
    assert "Где взять" in text
    assert "swap.mayan.finance" in text
    assert "jumper.exchange" in text
    assert text.index("Mayan") < text.index("Li.Fi")
