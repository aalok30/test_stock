from __future__ import annotations

from datetime import datetime, time

from .hours import IST, bar_close
from .models import Candle

SESSION_END = time(15, 30)


def is_placeholder(candle: Candle) -> bool:
    """Yahoo appends a flat 15:30 print with zero volume after the cash session."""
    local = candle.ts.astimezone(IST)
    if local.time() >= SESSION_END:
        return True
    return candle.volume <= 0 and candle.high == candle.low == candle.open == candle.close


def completed_candles(candles: list[Candle], now: datetime, minutes: int) -> list[Candle]:
    kept: list[Candle] = []
    for candle in candles:
        if is_placeholder(candle):
            continue
        if bar_close(candle.ts, minutes) <= now.astimezone(IST):
            kept.append(candle)
    return kept
