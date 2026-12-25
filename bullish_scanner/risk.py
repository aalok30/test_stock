from __future__ import annotations

from .models import Candle, EmaSnapshot, RiskPlan

TARGET1_R = 1.5
TARGET2_R = 2.5
MIN_RR = 1.5


def build_risk(candle: Candle, ema15: EmaSnapshot) -> RiskPlan | None:
    """Entry is the completed candle close. Stop sits under the candle low and EMA 20."""
    entry = round(candle.close, 2)
    stop = round(min(candle.low, ema15.ema20), 2)
    risk = round(entry - stop, 2)
    if risk <= 0:
        return None
    target1 = round(entry + TARGET1_R * risk, 2)
    target2 = round(entry + TARGET2_R * risk, 2)
    rr1 = round((target1 - entry) / risk, 2)
    rr2 = round((target2 - entry) / risk, 2)
    if rr1 < MIN_RR:
        return None
    return RiskPlan(
        entry=entry,
        stop=stop,
        target1=target1,
        target2=target2,
        risk=risk,
        rr_target1=rr1,
        rr_target2=rr2,
    )
