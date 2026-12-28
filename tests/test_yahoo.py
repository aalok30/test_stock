from bullish_scanner.yahoo import parse_chart


def test_parse_chart_skips_null_bars():
    payload = {
        "chart": {
            "result": [
                {
                    "timestamp": [1798083900, 1798084800],
                    "indicators": {
                        "quote": [
                            {
                                "open": [100.0, None],
                                "high": [101.0, None],
                                "low": [99.0, None],
                                "close": [100.5, None],
                                "volume": [1200, None],
                            }
                        ]
                    },
                }
            ]
        }
    }
    candles = parse_chart(payload)
    assert len(candles) == 1
    assert candles[0].close == 100.5
    assert candles[0].volume == 1200


def _payload():
    return {"chart": {"result": [{"timestamp": [1798083900], "indicators": {"quote": [
        {"open": [100.0], "high": [101.0], "low": [99.0], "close": [100.5], "volume": [1200]}
    ]}}]}}


def test_rate_limited_fetch_retries_and_reuses_cache():
    from datetime import datetime

    import httpx

    from bullish_scanner.hours import IST
    from bullish_scanner.yahoo import YahooCandles

    calls = []

    def handler(request):
        calls.append(request.url.params["range"])
        if len(calls) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json=_payload())

    source = YahooCandles(httpx.Client(transport=httpx.MockTransport(handler)), backoff_sec=0)
    now = datetime(2026, 12, 28, 10, 0, tzinfo=IST)
    assert len(source.completed("TEST.NS", "15m", "1mo", now, 15)) == 1
    assert len(source.completed("TEST.NS", "15m", "5d", now, 15)) == 1
    assert calls == ["1mo", "1mo"]
