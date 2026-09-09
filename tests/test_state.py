from pathlib import Path

from solana_bot.state import AlertState


def test_cooldown_and_improve(tmp_path: Path):
    state = AlertState(tmp_path / "state.json")
    key = "Jupiter:a:b:swap:USDC/USDT"
    assert state.should_alert(key, 25.0, cooldown_sec=10_000, improve_pp=15.0)
    state.mark(key, 25.0)
    assert not state.should_alert(key, 26.0, cooldown_sec=10_000, improve_pp=15.0)
    assert state.should_alert(key, 41.0, cooldown_sec=10_000, improve_pp=15.0)


def test_heartbeat_day_persists(tmp_path: Path):
    path = tmp_path / "state.json"
    state = AlertState(path)
    assert state.last_heartbeat_day() is None
    state.mark_heartbeat_day("2026-08-14")
    again = AlertState(path)
    assert again.last_heartbeat_day() == "2026-08-14"


def test_candidate_needs_two_fresh_observations(tmp_path: Path):
    state = AlertState(tmp_path / "state.json")
    args = {"min_edge_pct": 20.0, "required": 2, "max_age_sec": 300}
    assert not state.observe_candidate("route", 25.0, **args)
    assert state.observe_candidate("route", 24.0, **args)
