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
