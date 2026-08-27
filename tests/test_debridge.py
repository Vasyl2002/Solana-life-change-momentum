from solana_bot.venues.debridge import executable_out_human


def test_uses_recommended_not_theoretical():
    dst = {
        "decimals": 6,
        "amount": "159930000",
        "maxTheoreticalAmount": "159930000",
        "recommendedAmount": "94713724",
        "approximateUsdValue": 159.91,
        "recommendedApproximateUsdValue": 94.71,
    }
    assert abs(executable_out_human(dst) - 94.713724) < 1e-6


def test_no_recommended_means_not_executable():
    dst = {
        "decimals": 6,
        "amount": "159930000",
        "maxTheoreticalAmount": "159930000",
        "approximateUsdValue": 159.91,
    }
    assert executable_out_human(dst) == 0.0
