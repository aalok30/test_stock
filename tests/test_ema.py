from bullish_scanner.ema import ema_series, latest_ema
from tests.helpers import SESSION_START, rising_series


def test_ema_is_empty_until_the_seed_period():
    series = ema_series([1, 2, 3], 5)
    assert series == [None, None, None]


def test_ema_seeds_with_sma_then_smooths():
    values = [1, 2, 3, 4, 5, 6]
    series = ema_series(values, 3)
    assert series[0] is None
    assert series[1] is None
    assert series[2] == 2
    multiplier = 2 / 4
    expected = 4 * multiplier + 2 * (1 - multiplier)
    assert series[3] == expected


def test_latest_ema_needs_twenty_candles():
    short = rising_series(19, SESSION_START, 15)
    assert latest_ema(short) is None
    ready = rising_series(30, SESSION_START, 15)
    snapshot = latest_ema(ready)
    assert snapshot is not None
    assert snapshot.ema9 > snapshot.ema20
    assert snapshot.close > snapshot.ema9
