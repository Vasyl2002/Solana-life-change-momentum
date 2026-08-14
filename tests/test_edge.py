from solana_bot.curve import get_d, swap_out
from solana_bot.edge import edge, is_fat_hit, raw_amount, size_for_sol


def test_edge_zero_on_fair_swap():
    assert abs(edge(75.0, 75.0)) < 1e-12


def test_edge_twenty_percent():
    assert abs(edge(100.0, 120.0) - 0.20) < 1e-12
    assert is_fat_hit(100.0, 120.0, 0.20, 40.0)
    assert not is_fat_hit(100.0, 119.0, 0.20, 40.0)


def test_allbridge_style_stable_blowup():
    # July 2026-style hole: a few thousand USDT prints a mountain of USDC.
    in_usd = 4_000.0
    out_usd = 2_240_000.0
    assert edge(in_usd, out_usd) > 500
    assert is_fat_hit(in_usd, out_usd, 0.20, 40.0)


def test_dust_not_a_hit():
    assert not is_fat_hit(0.01, 1.0, 0.20, 40.0)


def test_size_for_one_sol():
    assert abs(size_for_sol(75.0, 1.0, 1.0) - 75.0) < 1e-9
    assert raw_amount(1.0, 9) == 1_000_000_000
    assert raw_amount(75.0, 6) == 75_000_000


def test_balanced_stableswap_is_almost_one_to_one():
    out = swap_out(1_000_000, 1_000_000, 75, amp=20, fee=0.0)
    assert 74 < out < 75


def test_imbalanced_stableswap_can_exceed_twenty_percent():
    # Cheap token in a drained pool: lots of vUSD vs little token.
    # Selling the scarce token into vUSD, then buying the fat side.
    vusd = swap_out(balance_in=5_000, balance_out=100_000, dx=75, amp=20, fee=0.001)
    out = swap_out(balance_in=100_000, balance_out=100_000, dx=vusd, amp=20, fee=0.001)
    assert out > 75 * 1.2


def test_get_d_symmetric():
    d = get_d(1000, 1000, 20)
    assert abs(d - 2000) < 1.0
