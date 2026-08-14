from pathlib import Path

from solana_bot.state import AlertState


def test_cooldown_and_improve(tmp_path: Path):
    state = AlertState(tmp_path / "state.json")
    key = "Jupiter:a:b:swap:USDC/USDT"
    assert state.should_alert(key, 25.0, cooldown_sec=10_000, improve_pp=15.0)
    state.mark(key, 25.0)
    assert not state.should_alert(key, 26.0, cooldown_sec=10_000, improve_pp=15.0)
    assert state.should_alert(key, 41.0, cooldown_sec=10_000, improve_pp=15.0)
