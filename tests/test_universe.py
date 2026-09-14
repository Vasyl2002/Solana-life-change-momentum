from solana_bot.models import Token
from solana_bot.tokens import SOL, STABLES, USDC, USDT
from solana_bot.universe import Universe, quote_pairs


def test_pairs_cover_usdt_usdc_and_sol():
    uni = Universe(
        top=[SOL, USDC, USDT],
        stables=list(STABLES),
        watch=[SOL, USDC, USDT, *STABLES],
    )
    pairs = quote_pairs(uni)
    mints = {(a.mint, b.mint) for a, b in pairs}
    assert (USDT.mint, USDC.mint) in mints
    assert (USDC.mint, USDT.mint) in mints
    assert (SOL.mint, USDC.mint) in mints
    # No meme tokens sneak in.
    for a, b in pairs:
        assert a.symbol != "BONK" and b.symbol != "BONK"
