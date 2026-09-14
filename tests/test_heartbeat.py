from datetime import datetime
from zoneinfo import ZoneInfo

from solana_bot.heartbeat import should_send_daily


KYIV = ZoneInfo("Europe/Kyiv")


def test_before_nine_no_ping():
    now = datetime(2026, 8, 14, 20, 59, tzinfo=KYIV)
    assert not should_send_daily(now, None, hour=21)


def test_at_nine_sends_once():
    now = datetime(2026, 8, 14, 21, 0, tzinfo=KYIV)
    assert should_send_daily(now, None, hour=21)
    assert not should_send_daily(now, "2026-08-14", hour=21)


def test_next_day_sends_again():
    now = datetime(2026, 8, 15, 21, 3, tzinfo=KYIV)
    assert should_send_daily(now, "2026-08-14", hour=21)
