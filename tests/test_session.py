from datetime import datetime

from bullish_scanner.hours import IST
from bullish_scanner.session import next_scan_time, session_stop


def test_morning_session_stops_at_1225():
    now = datetime(2026, 12, 24, 9, 10, tzinfo=IST)
    assert session_stop(now) == datetime(2026, 12, 24, 12, 25, tzinfo=IST)


def test_next_scan_waits_for_the_candle_close():
    now = datetime(2026, 12, 24, 10, 16, tzinfo=IST)
    assert next_scan_time(now) == datetime(2026, 12, 24, 10, 30, 20, tzinfo=IST)
