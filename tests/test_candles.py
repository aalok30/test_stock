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


def test_live_tick_between_candles_is_dropped():
    bar = candle(datetime(2026, 12, 28, 10, 0, tzinfo=IST), 100, 102, 99, 101, 5000)
    tick = candle(datetime(2026, 12, 28, 10, 7, 31, tzinfo=IST), 101, 101.5, 100.5, 101, 300)
    now = datetime(2026, 12, 28, 10, 40, tzinfo=IST)
    assert completed_candles([bar, tick], now, 15) == [bar]


def test_stale_series_is_rejected_during_the_session():
    from bullish_scanner.candles import is_fresh, latest_expected_bar

    now = datetime(2026, 12, 28, 10, 30, 20, tzinfo=IST)
    assert latest_expected_bar(now) == datetime(2026, 12, 28, 10, 15, tzinfo=IST)
    assert latest_expected_bar(datetime(2026, 12, 28, 15, 30, 20, tzinfo=IST)) == datetime(2026, 12, 28, 15, 15, tzinfo=IST)
    assert latest_expected_bar(datetime(2026, 12, 28, 9, 20, tzinfo=IST)) is None
    fresh = candle(datetime(2026, 12, 28, 10, 15, tzinfo=IST), 100, 101, 99, 100)
    stale = candle(datetime(2026, 12, 24, 15, 15, tzinfo=IST), 100, 101, 99, 100)
    assert is_fresh([fresh], now)
    assert not is_fresh([stale], now)
    assert is_fresh([stale], datetime(2026, 12, 26, 19, 0, tzinfo=IST))
