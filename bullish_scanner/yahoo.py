from __future__ import annotations

import threading
import time
from datetime import datetime
from urllib.parse import quote

import httpx

from .candles import completed_candles
from .hours import IST
from .models import Candle

CHART_HOSTS = (
    "https://query1.finance.yahoo.com",
    "https://query2.finance.yahoo.com",
)
# Yahoo answers 429 to full browser user-agent strings sent without browser cookies.
USER_AGENT = "Mozilla/5.0"
# Longest first, so a shorter request can reuse a longer series fetched in the same scan.
RANGE_ORDER = ("3mo", "1mo", "5d")
RANGE_DAYS = {"5d": 5, "1mo": 31, "3mo": 92}
RETRYABLE = {429, 500, 502, 503, 504}


class CandleFetchError(Exception):
    pass


def parse_chart(payload: dict) -> list[Candle]:
    try:
        result = payload["chart"]["result"][0]
        stamps = result.get("timestamp") or []
        quote_rows = result["indicators"]["quote"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise CandleFetchError(f"Unexpected Yahoo chart payload: {exc}") from exc

    candles: list[Candle] = []
    volumes = quote_rows.get("volume") or [None] * len(stamps)
    for index, stamp in enumerate(stamps):
        open_, high, low, close = (
            quote_rows["open"][index],
            quote_rows["high"][index],
            quote_rows["low"][index],
            quote_rows["close"][index],
        )
        if None in (open_, high, low, close):
            continue
        volume = volumes[index] or 0
        candles.append(
            Candle(
                datetime.fromtimestamp(stamp, IST),
                float(open_),
                float(high),
                float(low),
                float(close),
                float(volume),
            )
        )
    return candles


class YahooCandles:
    """Free NSE cash-market candles. 15-minute history is available for about 60 days."""

    def __init__(self, client: httpx.Client | None = None, attempts: int = 3, backoff_sec: float = 1.0):
        self.http = client or httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=15,
            limits=httpx.Limits(max_connections=16, max_keepalive_connections=16),
        )
        self.attempts = attempts
        self.backoff_sec = backoff_sec
        self._cache: dict[tuple[str, str, str], list[Candle]] = {}
        self._lock = threading.Lock()

    def close(self) -> None:
        self.http.close()

    def fetch(self, yahoo_symbol: str, interval: str, range_: str) -> list[Candle]:
        encoded = quote(yahoo_symbol, safe="")
        error: Exception | None = None
        for attempt in range(self.attempts):
            host = CHART_HOSTS[attempt % len(CHART_HOSTS)]
            try:
                response = self.http.get(
                    f"{host}/v8/finance/chart/{encoded}",
                    params={"interval": interval, "range": range_, "includePrePost": "false"},
                )
                if response.status_code == 404:
                    raise CandleFetchError(f"Yahoo has no candles for {yahoo_symbol}")
                if response.status_code in RETRYABLE:
                    error = CandleFetchError(f"HTTP {response.status_code}")
                    self._wait(attempt)
                    continue
                response.raise_for_status()
                return parse_chart(response.json())
            except CandleFetchError:
                raise
            except (httpx.HTTPError, ValueError) as exc:
                error = exc
                self._wait(attempt)
        raise CandleFetchError(f"Yahoo candles failed for {yahoo_symbol} {interval}: {error}")

    def _wait(self, attempt: int) -> None:
        if attempt < self.attempts - 1 and self.backoff_sec:
            time.sleep(self.backoff_sec * (2 ** attempt))

    def _cached(self, yahoo_symbol: str, interval: str, range_: str) -> list[Candle]:
        with self._lock:
            hit = self._cache.get((yahoo_symbol, interval, range_))
            if hit is not None:
                return hit
            if range_ in RANGE_ORDER:
                for longer in RANGE_ORDER[: RANGE_ORDER.index(range_)]:
                    hit = self._cache.get((yahoo_symbol, interval, longer))
                    if hit:
                        return _trim(hit, range_)
        candles = self.fetch(yahoo_symbol, interval, range_)
        with self._lock:
            self._cache[(yahoo_symbol, interval, range_)] = candles
        return candles

    def completed(self, yahoo_symbol: str, interval: str, range_: str, now: datetime, minutes: int) -> list[Candle]:
        return completed_candles(self._cached(yahoo_symbol, interval, range_), now, minutes)


def _trim(candles: list[Candle], range_: str) -> list[Candle]:
    """Cut a longer series down to roughly what Yahoo returns for the shorter range."""
    if range_ == "5d":
        days = sorted({candle.ts.date() for candle in candles})[-5:]
        return [candle for candle in candles if candle.ts.date() >= days[0]]
    cutoff = candles[-1].ts.timestamp() - RANGE_DAYS[range_] * 86400
    return [candle for candle in candles if candle.ts.timestamp() >= cutoff]
