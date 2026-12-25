from datetime import datetime

from bullish_scanner.candles import completed_candles, is_placeholder
from bullish_scanner.hours import IST
from tests.helpers import candle


def test_yahoo_closing_print_is_dropped():
    close_print = candle(datetime(2026, 12, 24, 15, 30, tzinfo=IST), 100, 100, 100, 100, 0)
    assert is_placeholder(close_print)


def test_forming_fifteen_minute_candle_is_excluded():
    done = candle(datetime(2026, 12, 24, 10, 0, tzinfo=IST), 100, 102, 99, 101, 5000)
    forming = candle(datetime(2026, 12, 24, 10, 15, tzinfo=IST), 101, 103, 100, 102, 4000)
    now = datetime(2026, 12, 24, 10, 20, tzinfo=IST)
    kept = completed_candles([done, forming], now, 15)
    assert kept == [done]


def test_last_session_hour_completes_at_1530():
    bar = candle(datetime(2026, 12, 24, 15, 15, tzinfo=IST), 100, 101, 99, 100.5, 8000)
    before_close = datetime(2026, 12, 24, 15, 20, tzinfo=IST)
    after_close = datetime(2026, 12, 24, 15, 30, tzinfo=IST)
    assert completed_candles([bar], before_close, 60) == []
    assert completed_candles([bar], after_close, 60) == [bar]
