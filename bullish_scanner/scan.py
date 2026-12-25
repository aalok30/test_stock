from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime

from .detector import inspect_bullish_candle
from .ema import latest_ema
from .models import Setup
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
    )


def scan_universe(
    stocks: list[Stock],
    now: datetime,
    client: YahooCandles | None = None,
    pause_sec: float = 0.15,
) -> ScanResult:
    source = client or YahooCandles()
    setups: list[Setup] = []
    failed: list[str] = []
    skipped: list[str] = []
    for index, stock in enumerate(stocks):
        try:
            candles_15 = source.completed(stock.yahoo_symbol, "15m", "1mo", now, 15)
            candles_60 = source.completed(stock.yahoo_symbol, "60m", "3mo", now, 60)
        except CandleFetchError:
            failed.append(stock.symbol)
            continue
        setup = evaluate_stock(stock, candles_15, candles_60)
        if setup is None:
            skipped.append(stock.symbol)
        else:
            setups.append(setup)
        if pause_sec and index < len(stocks) - 1:
            time.sleep(pause_sec)
    setups.sort(key=lambda item: item.score, reverse=True)
    return ScanResult(setups=setups, scanned=len(stocks), failed=tuple(failed), skipped=tuple(skipped))
