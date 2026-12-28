from __future__ import annotations

from datetime import datetime, time, timedelta

from .hours import IST, bar_close, is_trading_day, session_bounds
from .models import Candle

SESSION_START = time(9, 15)
SESSION_END = time(15, 30)


def is_placeholder(candle: Candle) -> bool:
    """Yahoo appends a flat 15:30 print with zero volume after the cash session."""
    local = candle.ts.astimezone(IST)
    if local.time() >= SESSION_END:
        return True
    return candle.volume <= 0 and candle.high == candle.low == candle.open == candle.close


def is_on_grid(candle: Candle, minutes: int) -> bool:
    """Live Yahoo responses can end with a tick stamped between candle opens."""
    local = candle.ts.astimezone(IST)
    if local.second or local.microsecond or local.time() < SESSION_START:
        return False
    since_open = (local.hour * 60 + local.minute) - (SESSION_START.hour * 60 + SESSION_START.minute)
    return since_open % minutes == 0


def completed_candles(candles: list[Candle], now: datetime, minutes: int) -> list[Candle]:
    kept: list[Candle] = []
    for candle in candles:
        if is_placeholder(candle) or not is_on_grid(candle, minutes):
            continue
        if bar_close(candle.ts, minutes) <= now.astimezone(IST):
            kept.append(candle)
    return kept


def latest_expected_bar(now: datetime, minutes: int = 15) -> datetime | None:
    """Open time of the newest bar that should be complete in today's session."""
    local = now.astimezone(IST)
    if not is_trading_day(local.date()):
        return None
    start, end = session_bounds(local.date())
    elapsed = int((min(local, end) - start).total_seconds() // 60)
    if elapsed < minutes:
        return None
    completed = elapsed // minutes
    if local >= end:
        completed = -(-int((end - start).total_seconds() // 60) // minutes)
    return start + timedelta(minutes=minutes * (completed - 1))


def is_fresh(candles: list[Candle], now: datetime, minutes: int = 15, slack_bars: int = 1) -> bool:
    """During a session, reject series whose newest candle lags the market."""
    expected = latest_expected_bar(now, minutes)
    if expected is None:
        return True
    if not candles:
        return False
    start, _ = session_bounds(expected.date())
    floor = max(start, expected - timedelta(minutes=minutes * slack_bars))
    return candles[-1].ts.astimezone(IST) >= floor
