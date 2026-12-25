"""Find upside pullbacks that held EMA 20 and then broke out."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

from .ema import ema_series
from .models import Candle
from .scan import chart_slice
from .universe import Stock
from .yahoo import CandleFetchError, YahooCandles


@dataclass(frozen=True)
class PullbackHit:
    timeframe: str
    pullback_time: datetime
    pullback_low: float
    breakout_time: datetime
    breakout_close: float
    thrust_pct: float
    last_close: float
    ema9: float
    ema20: float
    candles: tuple[Candle, ...]
    ema9_series: tuple[float | None, ...]
    ema20_series: tuple[float | None, ...]


@dataclass(frozen=True)
class PullbackSetup:
    symbol: str
    name: str
    hit: PullbackHit
    also_timeframe: str | None = None

    def to_dict(self) -> dict:
        hit = self.hit
        candles = []
        for index, candle in enumerate(hit.candles):
            ema9 = hit.ema9_series[index] if index < len(hit.ema9_series) else None
            ema20 = hit.ema20_series[index] if index < len(hit.ema20_series) else None
            candles.append(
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
        symbol = quote(self.symbol, safe="")
        return {
            "symbol": self.symbol,
            "name": self.name,
            "timeframe": hit.timeframe,
            "also_timeframe": self.also_timeframe,
            "pullback_time": hit.pullback_time.isoformat(),
            "pullback_low": round(hit.pullback_low, 2),
            "breakout_time": hit.breakout_time.isoformat(),
            "breakout_close": round(hit.breakout_close, 2),
            "thrust_pct": round(hit.thrust_pct, 2),
            "last_close": round(hit.last_close, 2),
            "ema9": round(hit.ema9, 2),
            "ema20": round(hit.ema20, 2),
            "candles": candles,
            "chartink_url": "https://chartink.com/stocks/" + quote(self.symbol.lower(), safe="") + ".html",
            "nse_chart_url": f"https://charting.nseindia.in/?symbol={symbol}",
        }


@dataclass(frozen=True)
class PullbackScan:
    setups: list[PullbackSetup]
    scanned: int
    failed: tuple[str, ...]


def detect_pullback(
    candles: list[Candle],
    timeframe: str,
    recent_bars: int,
    pullback_max: int,
    min_thrust: float,
) -> PullbackHit | None:
    """Return the latest upside pullback that held EMA 20 and then broke out."""
    if len(candles) < 40:
        return None
    closes = [candle.close for candle in candles]
    ema9 = ema_series(closes, 9)
    ema20 = ema_series(closes, 20)
    best: PullbackHit | None = None
    start = max(25, len(candles) - recent_bars)
    for index in range(start, len(candles)):
        if None in (ema9[index], ema20[index], ema20[index - 3], ema9[-1], ema20[-1]):
            continue
        bar = candles[index]
        span = bar.high - bar.low
        if span <= 0 or bar.close <= bar.open:
            continue
        if (bar.close - bar.open) / span < 0.60:
            continue
        if not (bar.close > ema9[index] > ema20[index] and ema20[index] > ema20[index - 3]):
            continue
        window = list(range(max(20, index - pullback_max), index))
        if len(window) < 2:
            continue
        lookback = list(range(max(20, index - 16), index))
        swing_high = max(candles[item].high for item in lookback)
        pullback_index = min(window, key=lambda item: candles[item].low)
        pullback_low = candles[pullback_index].low
        pullback_high = max(candles[item].high for item in window)
        retrace = (swing_high - pullback_low) / swing_high
        if retrace < 0.006 or retrace > 0.04:
            continue
        touched = False
        held = True
        for item in window:
            if candles[item].low <= ema9[item] * 1.002 or candles[item].low <= ema20[item] * 1.003:
                touched = True
            if candles[item].close < ema20[item] * 0.997:
                held = False
        if not touched or not held or bar.close <= pullback_high:
            continue
        after_high = max(candle.high for candle in candles[index:])
        thrust = (after_high - pullback_low) / pullback_low
        if thrust < min_thrust:
            continue
        last = candles[-1]
        if not (last.close > ema9[-1] and last.close > ema20[-1] and ema9[-1] > ema20[-1]):
            continue
        if last.close < bar.close * 0.992:
            continue
        chart_candles, ema9_series, ema20_series = chart_slice(candles)
        hit = PullbackHit(
            timeframe=timeframe,
            pullback_time=candles[pullback_index].ts,
            pullback_low=pullback_low,
            breakout_time=bar.ts,
            breakout_close=bar.close,
            thrust_pct=thrust * 100,
            last_close=last.close,
            ema9=ema9[-1],
            ema20=ema20[-1],
            candles=chart_candles,
            ema9_series=ema9_series,
            ema20_series=ema20_series,
        )
        if best is None or hit.breakout_time >= best.breakout_time:
            best = hit
    return best


def scan_pullbacks(
    stocks: list[Stock],
    now: datetime,
    client: YahooCandles | None = None,
    pause_sec: float = 0.08,
) -> PullbackScan:
    source = client or YahooCandles()
    setups: list[PullbackSetup] = []
    failed: list[str] = []
    for index, stock in enumerate(stocks):
        try:
            candles_60 = source.completed(stock.yahoo_symbol, "60m", "1mo", now, 60)
            candles_15 = source.completed(stock.yahoo_symbol, "15m", "5d", now, 15)
        except CandleFetchError:
            failed.append(stock.symbol)
            continue
        hit_60 = detect_pullback(candles_60, "1h", recent_bars=16, pullback_max=8, min_thrust=0.018)
        hit_15 = detect_pullback(candles_15, "15m", recent_bars=40, pullback_max=12, min_thrust=0.022)
        chosen = hit_60 or hit_15
        if chosen is not None:
            also = None
            if hit_60 is not None and hit_15 is not None:
                also = "15m"
            setups.append(PullbackSetup(stock.symbol, stock.name, chosen, also))
        if pause_sec and index < len(stocks) - 1:
            time.sleep(pause_sec)
    setups.sort(key=lambda setup: setup.hit.thrust_pct, reverse=True)
    return PullbackScan(setups=setups, scanned=len(stocks), failed=tuple(failed))
