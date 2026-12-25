from __future__ import annotations

from .models import Candle, EmaSnapshot


def ema_series(values: list[float], period: int) -> list[float | None]:
    """EMA seeded with the SMA of the first `period` values.

    Values before the seed are None. This matches the usual charting EMA,
    so EMA 20 is stable once 20 completed candles exist.
    """
    if period <= 0:
        raise ValueError("EMA period must be positive")
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    multiplier = 2 / (period + 1)
    prev = seed
    for index in range(period, len(values)):
        prev = values[index] * multiplier + prev * (1 - multiplier)
        out[index] = prev
    return out


def latest_ema(candles: list[Candle], fast: int = 9, slow: int = 20) -> EmaSnapshot | None:
    if len(candles) < slow:
        return None
    closes = [candle.close for candle in candles]
    fast_series = ema_series(closes, fast)
    slow_series = ema_series(closes, slow)
    ema_fast = fast_series[-1]
    ema_slow = slow_series[-1]
    if ema_fast is None or ema_slow is None:
        return None
    return EmaSnapshot(ema9=ema_fast, ema20=ema_slow, close=candles[-1].close)
