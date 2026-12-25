from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from urllib.parse import quote

# NSE Technical Charting loads cash bars only for the equity ticker, such as YESBANK-EQ.
# A bare symbol opens the chart and then returns no candles.
_NSE_INTERVAL = {"15m": "15", "1h": "60"}


def nse_chart_url(symbol: str, timeframe: str) -> str:
    interval = _NSE_INTERVAL[timeframe]
    chart_symbol = quote(f"{symbol}-EQ", safe="")
    return f"https://charting.nseindia.in/?symbol={chart_symbol}&interval={interval}"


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
    candles: tuple[Candle, ...] = ()
    ema9_series: tuple[float | None, ...] = ()
    ema20_series: tuple[float | None, ...] = ()
    resistance: float | None = None

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["candle_time"] = self.candle_time.isoformat()
        payload.pop("ema9_series", None)
        payload.pop("ema20_series", None)
        payload["candles"] = []
        for index, candle in enumerate(self.candles):
            ema9 = self.ema9_series[index] if index < len(self.ema9_series) else None
            ema20 = self.ema20_series[index] if index < len(self.ema20_series) else None
            payload["candles"].append(
                {
                    "ts": candle.ts.isoformat(),
                    "open": candle.open,
                    "high": candle.high,
                    "low": candle.low,
                    "close": candle.close,
                    "volume": candle.volume,
                    "ema9": None if ema9 is None else round(ema9, 4),
                    "ema20": None if ema20 is None else round(ema20, 4),
                }
            )
        payload["chartink_url"] = (
            "https://chartink.com/stocks/" + quote(self.symbol.lower(), safe="") + ".html"
        )
        payload["nse_chart_url"] = nse_chart_url(self.symbol, "15m")
        return payload
