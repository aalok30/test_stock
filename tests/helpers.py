from __future__ import annotations

from datetime import datetime, timedelta

from bullish_scanner.hours import IST
from bullish_scanner.models import Candle


def candle(
    ts: datetime,
    open_: float,
    high: float,
    low: float,
    close: float,
    volume: float = 1000,
) -> Candle:
    return Candle(ts, open_, high, low, close, volume)


def rising_series(count: int, start: datetime, step_minutes: int, start_price: float = 100.0) -> list[Candle]:
    candles: list[Candle] = []
    price = start_price
    for index in range(count):
        open_ = price
        close = price + 1.2
        candles.append(
            candle(
                start + timedelta(minutes=step_minutes * index),
                open_,
                close + 0.1,
                open_ - 0.1,
                close,
                1000 + index,
            )
        )
        price = close
    return candles


SESSION_START = datetime(2026, 12, 24, 9, 15, tzinfo=IST)
