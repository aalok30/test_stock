from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime


@dataclass(frozen=True)
class Candle:
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    @property
    def range(self) -> float:
        return self.high - self.low

    @property
    def body(self) -> float:
        return abs(self.close - self.open)

    @property
    def bullish(self) -> bool:
        return self.close > self.open


@dataclass(frozen=True)
class EmaSnapshot:
    ema9: float
    ema20: float
    close: float

    @property
    def bullish_stack(self) -> bool:
        return self.ema9 > self.ema20 and self.close > self.ema9 and self.close > self.ema20


@dataclass(frozen=True)
class RiskPlan:
    entry: float
    stop: float
    target1: float
    target2: float
    risk: float
    rr_target1: float
    rr_target2: float


@dataclass(frozen=True)
class Setup:
    symbol: str
    name: str
    candle_time: datetime
    score: int
    label: str
    reasons: tuple[str, ...]
    risk: RiskPlan
    ema15: EmaSnapshot
    ema60: EmaSnapshot
    volume_ratio: float
    body_pct: float
    upper_wick_pct: float

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["candle_time"] = self.candle_time.isoformat()
        return payload
