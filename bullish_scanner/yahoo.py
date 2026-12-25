from __future__ import annotations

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

    def __init__(self, client: httpx.Client | None = None):
        self.http = client or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=15)

    def fetch(self, yahoo_symbol: str, interval: str, range_: str) -> list[Candle]:
        encoded = quote(yahoo_symbol, safe="")
        error: Exception | None = None
        for host in CHART_HOSTS:
            try:
                response = self.http.get(
                    f"{host}/v8/finance/chart/{encoded}",
                    params={"interval": interval, "range": range_, "includePrePost": "false"},
                )
                response.raise_for_status()
                return parse_chart(response.json())
            except (httpx.HTTPError, ValueError, CandleFetchError) as exc:
                error = exc
        raise CandleFetchError(f"Yahoo candles failed for {yahoo_symbol} {interval}: {error}")

    def completed(self, yahoo_symbol: str, interval: str, range_: str, now: datetime, minutes: int) -> list[Candle]:
        return completed_candles(self.fetch(yahoo_symbol, interval, range_), now, minutes)
