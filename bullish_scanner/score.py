from __future__ import annotations

from .detector import CandleCheck
from .models import EmaSnapshot


def label_for(score: int) -> str:
    if score >= 85:
        return "Very Strong Bullish"
    if score >= 75:
        return "Strong Bullish"
    if score >= 60:
        return "Bullish"
    return "Weak"


def score_setup(check: CandleCheck, ema15: EmaSnapshot, ema60: EmaSnapshot) -> tuple[int, tuple[str, ...]]:
    """Score a setup that already passed the hard candle rules. Maximum is 100."""
    points = 0
    reasons: list[str] = []

    if ema15.ema9 > ema15.ema20:
        points += 15
        reasons.append("15-minute EMA 9 is above EMA 20")
    if ema15.close > ema15.ema9 and ema15.close > ema15.ema20:
        points += 10
        reasons.append("15-minute close is above both EMAs")

    if ema60.ema9 > ema60.ema20:
        points += 15
        reasons.append("1-hour EMA 9 is above EMA 20")
    if ema60.close > ema60.ema20:
        points += 10
        reasons.append("1-hour close is above EMA 20")

    body_points = min(15, round((check.body_pct - 0.65) / 0.35 * 15)) if check.body_pct >= 0.65 else 0
    points += max(body_points, 8 if check.body_pct >= 0.65 else 0)
    reasons.append(f"body strength {check.body_pct:.0%}")

    wick_room = max(0.0, 0.15 - check.upper_wick_pct)
    points += min(10, round(wick_room / 0.15 * 10))
    reasons.append(f"upper wick {check.upper_wick_pct:.0%}")

    if check.volume_ratio >= 1.5:
        volume_points = min(15, 8 + round((check.volume_ratio - 1.5) * 4))
        points += volume_points
        reasons.append(f"volume {check.volume_ratio:.2f}x average")

    if check.resistance is not None:
        points += 10
        reasons.append("close broke recent resistance")

    return min(points, 100), tuple(reasons)
