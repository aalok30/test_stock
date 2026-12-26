"""Find a 9 EMA pullback after a burst of buying, with buyers returning near the average."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

from .ema import ema_series
from .models import Candle, nse_chart_url
from .scan import chart_slice
from .universe import Stock
from .yahoo import CandleFetchError, YahooCandles

MIN_SCORE = 72
MIN_TURNOVER = 750_000


@dataclass(frozen=True)
class Ema9Hit:
    pullback_time: datetime
    pullback_low: float
    impulse_low: float
    impulse_high: float
    thrust_pct: float
    retrace_pct: float
    confirm_time: datetime
    confirm_close: float
    last_close: float
    ema9: float
    ema20: float
    impulse_volume_ratio: float
    pullback_volume_ratio: float
    confirm_volume_ratio: float
    extension_pct: float
    score: int
    reasons: tuple[str, ...]
    candles: tuple[Candle, ...]
    ema9_series: tuple[float | None, ...]
    ema20_series: tuple[float | None, ...]
    hour_ema9: float
    hour_ema20: float
    hour_close: float


@dataclass(frozen=True)
class Ema9Setup:
    symbol: str
    name: str
    hit: Ema9Hit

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
        risk_per_share = hit.last_close - _stop(hit)
        stop = _stop(hit)
        target1 = hit.last_close + 1.5 * risk_per_share
        target2 = hit.last_close + 2.5 * risk_per_share
        return {
            "symbol": self.symbol,
            "name": self.name,
            "timeframe": "15m",
            "score": hit.score,
            "pullback_time": hit.pullback_time.isoformat(),
            "pullback_low": round(hit.pullback_low, 2),
            "impulse_low": round(hit.impulse_low, 2),
            "impulse_high": round(hit.impulse_high, 2),
            "thrust_pct": round(hit.thrust_pct, 2),
            "retrace_pct": round(hit.retrace_pct, 2),
            "confirm_time": hit.confirm_time.isoformat(),
            "confirm_close": round(hit.confirm_close, 2),
            "last_close": round(hit.last_close, 2),
            "ema9": round(hit.ema9, 2),
            "ema20": round(hit.ema20, 2),
            "hour_ema9": round(hit.hour_ema9, 2),
            "hour_ema20": round(hit.hour_ema20, 2),
            "impulse_volume_ratio": round(hit.impulse_volume_ratio, 2),
            "pullback_volume_ratio": round(hit.pullback_volume_ratio, 2),
            "confirm_volume_ratio": round(hit.confirm_volume_ratio, 2),
            "extension_pct": round(hit.extension_pct, 2),
            "reasons": list(hit.reasons),
            "risk": {
                "entry": round(hit.last_close, 2),
                "stop": round(stop, 2),
                "target1": round(target1, 2),
                "target2": round(target2, 2),
                "rr_target1": 1.5,
                "rr_target2": 2.5,
            },
            "candles": candles,
            "chartink_url": "https://chartink.com/stocks/" + quote(self.symbol.lower(), safe="") + ".html",
            "nse_chart_url": nse_chart_url(self.symbol, "15m"),
        }


@dataclass(frozen=True)
class Ema9Scan:
    setups: list[Ema9Setup]
    scanned: int
    failed: tuple[str, ...]


def _stop_price(last_close: float, pullback_low: float, ema20: float) -> float:
    risk = last_close - pullback_low
    if risk < last_close * 0.004:
        return min(pullback_low, ema20)
    return pullback_low


def _stop(hit: Ema9Hit) -> float:
    return _stop_price(hit.last_close, hit.pullback_low, hit.ema20)


def _liquid(candles: list[Candle]) -> bool:
    window = candles[-20:]
    if len(window) < 20 or candles[-1].close < 30:
        return False
    turnover = sum(candle.close * candle.volume for candle in window) / len(window)
    average_volume = sum(candle.volume for candle in window) / len(window)
    return turnover >= MIN_TURNOVER and average_volume >= 5000


def _hour_trend(candles_60: list[Candle]) -> tuple[float, float, float] | None:
    if len(candles_60) < 24:
        return None
    closes = [candle.close for candle in candles_60]
    ema9 = ema_series(closes, 9)
    ema20 = ema_series(closes, 20)
    if None in (ema9[-1], ema20[-1], ema20[-4]):
        return None
    if not (ema9[-1] > ema20[-1] and candles_60[-1].close > ema20[-1] and ema20[-1] > ema20[-4]):
        return None
    return ema9[-1], ema20[-1], candles_60[-1].close


def detect_ema9_pullback(candles: list[Candle], candles_60: list[Candle]) -> Ema9Hit | None:
    """Return a current 9 EMA pullback only when momentum, support, and renewed buying all line up."""
    if len(candles) < 50 or not _liquid(candles):
        return None
    hour = _hour_trend(candles_60)
    if hour is None:
        return None
    closes = [candle.close for candle in candles]
    ema9 = ema_series(closes, 9)
    ema20 = ema_series(closes, 20)
    last = len(candles) - 1
    if None in (ema9[last], ema20[last], ema20[last - 4]):
        return None
    if not (
        candles[last].close > ema9[last] > ema20[last]
        and candles[last].close > ema20[last]
        and ema20[last] > ema20[last - 4]
    ):
        return None
    extension = (candles[last].close - ema9[last]) / ema9[last]
    if extension < 0 or extension > 0.015:
        return None

    high_idx = max(range(last - 16, last - 2), key=lambda index: candles[index].high)
    swing_high = candles[high_idx].high
    low_from = max(20, high_idx - 12)
    low_idx = min(range(low_from, high_idx), key=lambda index: candles[index].low)
    swing_low = candles[low_idx].low
    if swing_low <= 0 or candles[high_idx].ts.date() != candles[low_idx].ts.date():
        return None
    thrust = (swing_high - swing_low) / swing_low
    if thrust < 0.025:
        return None

    strong_candle = False
    for index in range(low_idx, high_idx + 1):
        bar = candles[index]
        span = bar.high - bar.low
        if span <= 0 or bar.close <= bar.open:
            continue
        if (bar.close - bar.open) / span >= 0.55 and (bar.high - bar.close) / span <= 0.35:
            strong_candle = True
            break
    if not strong_candle:
        return None

    prior = candles[max(0, low_idx - 20) : low_idx]
    if len(prior) < 10:
        return None
    prior_avg = sum(candle.volume for candle in prior) / len(prior)
    if prior_avg <= 0:
        return None
    impulse_peak = max(candles[index].volume for index in range(low_idx, high_idx + 1))
    impulse_ratio = impulse_peak / prior_avg
    if impulse_ratio < 2.5:
        return None

    pull_idx = min(range(high_idx + 1, last + 1), key=lambda index: candles[index].low)
    # The impulse high has to be recent. A stock that peaked and then drifted for hours is not this setup.
    if pull_idx >= last or last - high_idx > 12:
        return None
    pull_low = candles[pull_idx].low
    retrace = (swing_high - pull_low) / swing_high
    if retrace < 0.006 or retrace > 0.035:
        return None
    if (swing_high - pull_low) > 0.55 * (swing_high - swing_low):
        return None

    tagged = False
    for index in range(high_idx + 1, pull_idx + 1):
        if ema9[index] is None or ema20[index] is None:
            return None
        if candles[index].low <= ema9[index] * 1.004:
            tagged = True
        if candles[index].close < ema20[index] * 0.997 or candles[index].close < ema9[index] * 0.992:
            return None
    if not tagged:
        return None

    impulse_avg = sum(candles[index].volume for index in range(low_idx, high_idx + 1)) / (high_idx - low_idx + 1)
    pull_bars = candles[high_idx + 1 : pull_idx + 1]
    pull_avg = sum(candle.volume for candle in pull_bars) / len(pull_bars)
    if impulse_avg <= 0 or pull_avg > impulse_avg * 0.80:
        return None

    quiet = candles[pull_idx : last]
    quiet_avg = sum(candle.volume for candle in quiet) / len(quiet)
    if quiet_avg <= 0:
        return None

    confirm = None
    for index in range(max(pull_idx + 1, last - 3), last + 1):
        bar = candles[index]
        span = bar.high - bar.low
        if span <= 0 or ema9[index] is None:
            continue
        bullish = bar.close > bar.open and (bar.close - bar.low) / span >= 0.55
        upper_wick = (bar.high - bar.close) / span
        if bullish and upper_wick <= 0.40 and bar.close > ema9[index] and bar.volume >= quiet_avg * 1.4:
            confirm = index
    if confirm is None:
        return None
    if candles[last].close < candles[confirm].close * 0.994:
        return None
    if _stop_price(candles[last].close, pull_low, ema20[last]) >= candles[last].close:
        return None
    last_bar = candles[last]
    last_span = last_bar.high - last_bar.low
    if last_span > 0 and last_bar.close < last_bar.open and (last_bar.high - last_bar.close) / last_span > 0.45:
        return None

    confirm_ratio = candles[confirm].volume / quiet_avg
    pull_ratio = pull_avg / impulse_avg
    score = 40
    score += min(15, int(thrust * 180))
    score += min(12, int((impulse_ratio - 2.5) * 3))
    score += 10 if any(candles[index].low <= ema9[index] * 1.001 for index in range(high_idx + 1, pull_idx + 1)) else 6
    score += 8 if pull_ratio <= 0.55 else 4
    score += min(10, int((confirm_ratio - 1.4) * 3))
    score += 8
    if extension > 0.010:
        score -= 6
    score = max(0, min(100, score))
    if score < MIN_SCORE:
        return None

    hour_ema9, hour_ema20, hour_close = hour
    reasons = (
        f"Buying impulse ran {thrust * 100:.2f}% from {swing_low:.2f} to {swing_high:.2f}, with peak volume {impulse_ratio:.2f} times the prior average.",
        f"The pullback gave back {retrace * 100:.2f}% and tagged the 15-minute EMA 9 near {pull_low:.2f}, while closes stayed above EMA 20.",
        f"Pullback volume cooled to {pull_ratio:.2f} times the impulse average, so the dip was controlled.",
        f"Buyers returned on the {candles[confirm].ts.strftime('%d %b %H:%M')} candle, closing at {candles[confirm].close:.2f} with volume {confirm_ratio:.2f} times the quiet pullback.",
        f"Last close {candles[last].close:.2f} is {extension * 100:.2f}% above EMA 9 at {ema9[last]:.2f}, and EMA 9 is above EMA 20 at {ema20[last]:.2f}.",
        f"The 1-hour trend agrees: close {hour_close:.2f}, EMA 9 {hour_ema9:.2f}, EMA 20 {hour_ema20:.2f}.",
    )
    chart_candles, ema9_series, ema20_series = chart_slice(candles)
    return Ema9Hit(
        pullback_time=candles[pull_idx].ts,
        pullback_low=pull_low,
        impulse_low=swing_low,
        impulse_high=swing_high,
        thrust_pct=thrust * 100,
        retrace_pct=retrace * 100,
        confirm_time=candles[confirm].ts,
        confirm_close=candles[confirm].close,
        last_close=candles[last].close,
        ema9=ema9[last],
        ema20=ema20[last],
        impulse_volume_ratio=impulse_ratio,
        pullback_volume_ratio=pull_ratio,
        confirm_volume_ratio=confirm_ratio,
        extension_pct=extension * 100,
        score=score,
        reasons=reasons,
        candles=chart_candles,
        ema9_series=ema9_series,
        ema20_series=ema20_series,
        hour_ema9=hour_ema9,
        hour_ema20=hour_ema20,
        hour_close=hour_close,
    )


def _fetch(source: YahooCandles, symbol: str, interval: str, range_: str, now: datetime, minutes: int) -> list[Candle]:
    try:
        return source.completed(symbol, interval, range_, now, minutes)
    except CandleFetchError:
        time.sleep(0.4)
        return source.completed(symbol, interval, range_, now, minutes)


def scan_ema9_pullbacks(
    stocks: list[Stock],
    now: datetime,
    client: YahooCandles | None = None,
    pause_sec: float = 0.04,
) -> Ema9Scan:
    source = client or YahooCandles()
    setups: list[Ema9Setup] = []
    failed: list[str] = []
    for index, stock in enumerate(stocks):
        try:
            candles_15 = _fetch(source, stock.yahoo_symbol, "15m", "5d", now, 15)
            hit = None
            if len(candles_15) >= 50 and _liquid(candles_15):
                candles_60 = _fetch(source, stock.yahoo_symbol, "60m", "1mo", now, 60)
                hit = detect_ema9_pullback(candles_15, candles_60)
        except CandleFetchError:
            failed.append(stock.symbol)
            continue
        if hit is not None:
            setups.append(Ema9Setup(stock.symbol, stock.name, hit))
        if pause_sec and index < len(stocks) - 1:
            time.sleep(pause_sec)
    setups.sort(key=lambda setup: (setup.hit.score, setup.hit.thrust_pct), reverse=True)
    return Ema9Scan(setups=setups, scanned=len(stocks), failed=tuple(failed))
