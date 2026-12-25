from datetime import timedelta

from bullish_scanner.models import nse_chart_url
from bullish_scanner.pullback import PullbackSetup, detect_pullback
from bullish_scanner.universe import load_universe
from tests.helpers import SESSION_START, candle, rising_series


def test_nifty200_universe_has_two_hundred_symbols():
    stocks = load_universe("nifty200")
    assert len(stocks) == 200
    assert any(stock.symbol == "HAL" for stock in stocks)
    assert any(stock.symbol == "WAAREEENER" for stock in stocks)


def _pullback_breakout_series():
    trend = rising_series(36, SESSION_START, 60, start_price=100)
    last = trend[-1]
    pullback = []
    price = last.close
    for step in range(4):
        open_ = price
        close = price - 0.7
        pullback.append(
            candle(
                last.ts + timedelta(minutes=60 * (step + 1)),
                open_,
                open_ + 0.05,
                close - 0.2,
                close,
                900,
            )
        )
        price = close
    swing_high = max(item.high for item in trend[-6:])
    breakout = candle(
        pullback[-1].ts + timedelta(minutes=60),
        price,
        swing_high + 2.4,
        price - 0.05,
        swing_high + 2.1,
        4000,
    )
    hold = candle(
        breakout.ts + timedelta(minutes=60),
        breakout.close,
        breakout.close + 0.4,
        breakout.close - 0.2,
        breakout.close + 0.2,
        1800,
    )
    return trend + pullback + [breakout, hold]


def test_detects_upside_pullback_then_breakout():
    candles = _pullback_breakout_series()
    hit = detect_pullback(candles, "1h", recent_bars=16, pullback_max=8, min_thrust=0.018)
    assert hit is not None
    assert hit.breakout_close == candles[-2].close
    assert hit.pullback_low < hit.breakout_close
    assert hit.last_close > hit.ema20


def test_downtrend_is_not_an_upside_pullback_breakout():
    candles = rising_series(30, SESSION_START, 60, start_price=140)
    falling = []
    price = candles[-1].close
    for step in range(12):
        open_ = price
        close = price - 1.1
        falling.append(
            candle(
                candles[-1].ts + timedelta(minutes=60 * (step + 1)),
                open_,
                open_ + 0.1,
                close - 0.1,
                close,
                1200,
            )
        )
        price = close
    hit = detect_pullback(candles + falling, "1h", recent_bars=16, pullback_max=8, min_thrust=0.018)
    assert hit is None


def test_pullback_nse_chart_opens_the_equity_symbol_on_the_setup_timeframe():
    candles = _pullback_breakout_series()
    hit = detect_pullback(candles, "1h", recent_bars=16, pullback_max=8, min_thrust=0.018)
    assert hit is not None
    setup = PullbackSetup("YESBANK", "Yes Bank Ltd.", hit)
    assert setup.to_dict()["nse_chart_url"] == "https://charting.nseindia.in/?symbol=YESBANK-EQ&interval=60"
    assert nse_chart_url("M&M", "15m") == "https://charting.nseindia.in/?symbol=M%26M-EQ&interval=15"
