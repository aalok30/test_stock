from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from typing import TypeVar

from .candles import is_fresh
from .detector import inspect_bullish_candle
from .ema import ema_series, latest_ema
from .models import Candle, Setup
from .risk import build_risk
from .score import label_for, score_setup
from .universe import Stock
from .yahoo import CandleFetchError, YahooCandles


@dataclass(frozen=True)
class ScanResult:
    setups: list[Setup]
    scanned: int
    failed: tuple[str, ...]
    skipped: tuple[str, ...]


CHART_BARS = 48
WORKERS = 8
T = TypeVar("T")


def scan_parallel(stocks: list[Stock], check: Callable[[Stock], T | None], workers: int = WORKERS) -> tuple[list[T], list[str]]:
    """Run `check` for every stock on a small thread pool, keeping input order."""

    def run(stock: Stock) -> tuple[T | None, bool]:
        try:
            return check(stock), True
        except CandleFetchError:
            return None, False

    if workers <= 1:
        outcomes = [run(stock) for stock in stocks]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            outcomes = list(pool.map(run, stocks))
    hits = [hit for hit, ok in outcomes if ok and hit is not None]
    failed = [stock.symbol for stock, (_, ok) in zip(stocks, outcomes) if not ok]
    return hits, failed


def chart_slice(candles_15: list[Candle]) -> tuple[tuple[Candle, ...], tuple[float | None, ...], tuple[float | None, ...]]:
    """Keep the recent 15-minute bars and the EMA values computed on the full series."""
    closes = [candle.close for candle in candles_15]
    ema9 = ema_series(closes, 9)
    ema20 = ema_series(closes, 20)
    start = max(0, len(candles_15) - CHART_BARS)
    return tuple(candles_15[start:]), tuple(ema9[start:]), tuple(ema20[start:])


def evaluate_stock(stock: Stock, candles_15: list, candles_60: list) -> Setup | None:
    check = inspect_bullish_candle(candles_15)
    if not check.passed:
        return None
    ema15 = latest_ema(candles_15)
    ema60 = latest_ema(candles_60)
    if ema15 is None or ema60 is None:
        return None
    if not ema15.bullish_stack:
        return None
    if not (ema60.ema9 > ema60.ema20 and ema60.close > ema60.ema20):
        return None
    risk = build_risk(candles_15[-1], ema15)
    if risk is None:
        return None
    score, reasons = score_setup(check, ema15, ema60)
    chart_candles, ema9_series, ema20_series = chart_slice(candles_15)
    return Setup(
        symbol=stock.symbol,
        name=stock.name,
        candle_time=candles_15[-1].ts,
        score=score,
        label=label_for(score),
        reasons=reasons,
        risk=risk,
        ema15=ema15,
        ema60=ema60,
        volume_ratio=check.volume_ratio,
        body_pct=check.body_pct,
        upper_wick_pct=check.upper_wick_pct,
        candles=chart_candles,
        ema9_series=ema9_series,
        ema20_series=ema20_series,
        resistance=check.resistance,
    )


def scan_universe(
    stocks: list[Stock],
    now: datetime,
    client: YahooCandles | None = None,
    workers: int = WORKERS,
) -> ScanResult:
    source = client or YahooCandles()

    def check(stock: Stock) -> Setup | None:
        candles_15 = source.completed(stock.yahoo_symbol, "15m", "1mo", now, 15)
        if not is_fresh(candles_15, now) or not inspect_bullish_candle(candles_15).passed:
            return None
        candles_60 = source.completed(stock.yahoo_symbol, "60m", "3mo", now, 60)
        return evaluate_stock(stock, candles_15, candles_60)

    setups, failed = scan_parallel(stocks, check, workers)
    found = {setup.symbol for setup in setups} | set(failed)
    skipped = [stock.symbol for stock in stocks if stock.symbol not in found]
    setups.sort(key=lambda item: item.score, reverse=True)
    return ScanResult(setups=setups, scanned=len(stocks), failed=tuple(failed), skipped=tuple(skipped))
