from datetime import timedelta

from bullish_scanner.detector import inspect_bullish_candle
from tests.helpers import SESSION_START, candle


def _base_history():
    candles = []
    price = 100.0
    for index in range(20):
        candles.append(
            candle(
                SESSION_START + timedelta(minutes=15 * index),
                price,
                price + 1,
                price - 0.4,
                price + 0.3,
                1000,
            )
        )
        price += 0.2
    return candles


def test_strong_breakout_candle_passes():
    history = _base_history()
    signal = candle(
        SESSION_START + timedelta(minutes=15 * 20),
        104.0,
        106.2,
        103.9,
        106.0,
        2000,
    )
    check = inspect_bullish_candle(history + [signal])
    assert check.passed, check.reasons
    assert check.body_pct >= 0.65
    assert check.upper_wick_pct < 0.15
    assert check.volume_ratio >= 1.5


def test_weak_body_is_rejected():
    history = _base_history()
    signal = candle(
        SESSION_START + timedelta(minutes=15 * 20),
        104.0,
        106.5,
        103.8,
        104.4,
        2500,
    )
    check = inspect_bullish_candle(history + [signal])
    assert not check.passed
    assert any("body strength" in reason for reason in check.reasons)


def test_long_upper_wick_is_rejected():
    history = _base_history()
    signal = candle(
        SESSION_START + timedelta(minutes=15 * 20),
        104.0,
        107.0,
        103.9,
        106.2,
        2500,
    )
    check = inspect_bullish_candle(history + [signal])
    assert not check.passed
    assert any("upper wick" in reason for reason in check.reasons)
