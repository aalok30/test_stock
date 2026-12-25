from __future__ import annotations

from dataclasses import dataclass

from .models import Candle

BODY_MIN = 0.65
UPPER_WICK_MAX = 0.15
VOLUME_MULT = 1.5
VOLUME_LOOKBACK = 20
RESISTANCE_LOOKBACK = 20


@dataclass(frozen=True)
class CandleCheck:
    passed: bool
    reasons: tuple[str, ...]
    body_pct: float
    upper_wick_pct: float
    volume_ratio: float
    resistance: float | None


def _pct(part: float, whole: float) -> float:
    if whole <= 0:
        return 0.0
    return part / whole


def inspect_bullish_candle(candles: list[Candle]) -> CandleCheck:
    """Judge the latest completed 15-minute candle against the bullish rules."""
    reasons: list[str] = []
    if len(candles) < VOLUME_LOOKBACK + 1:
        return CandleCheck(False, ("not enough 15-minute candles",), 0.0, 0.0, 0.0, None)

    candle = candles[-1]
    prior = candles[-(VOLUME_LOOKBACK + 1) : -1]
    span = candle.range
    body_pct = _pct(candle.body, span)
    upper_wick = candle.high - max(candle.open, candle.close)
    upper_wick_pct = _pct(upper_wick, span)
    avg_volume = sum(item.volume for item in prior) / len(prior)
    volume_ratio = candle.volume / avg_volume if avg_volume > 0 else 0.0
    resistance = max(item.high for item in candles[-(RESISTANCE_LOOKBACK + 1) : -1])

    if not candle.bullish:
        reasons.append("candle is not green")
    if span <= 0:
        reasons.append("candle has no range")
    if body_pct < BODY_MIN:
        reasons.append(f"body strength {body_pct:.0%} is below 65%")
    if upper_wick_pct >= UPPER_WICK_MAX:
        reasons.append(f"upper wick {upper_wick_pct:.0%} is not below 15%")
    if volume_ratio < VOLUME_MULT:
        reasons.append(f"volume {volume_ratio:.2f}x is below 1.5x the 20-candle average")
    if candle.close <= resistance:
        reasons.append("close did not break the recent resistance high")

    return CandleCheck(
        passed=not reasons,
        reasons=tuple(reasons),
        body_pct=body_pct,
        upper_wick_pct=upper_wick_pct,
        volume_ratio=volume_ratio,
        resistance=resistance,
    )
