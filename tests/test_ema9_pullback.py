from datetime import timedelta

from bullish_scanner.ema9_pullback import Ema9Setup, detect_ema9_pullback
from bullish_scanner.universe import load_universe
from tests.helpers import SESSION_START, candle, rising_series


def _hour_trend():
    return rising_series(30, SESSION_START, 60, start_price=90)


def _valid_setup():
    candles = rising_series(42, SESSION_START - timedelta(days=1), 15, start_price=200)
    # rising_series volume is small; lift it so the name clears the turnover filter.
    candles = [
        candle(item.ts, item.open, item.high, item.low, item.close, 8000)
        for item in candles
    ]
    stamp = candles[-1].ts
    price = candles[-1].close
    for _step in range(4):
        stamp += timedelta(minutes=15)
        open_ = price
        close = price + 2.4
        candles.append(candle(stamp, open_, close + 0.2, open_ - 0.1, close, 24000))
        price = close
    impulse_high = candles[-1].high
    for _step in range(4):
        stamp += timedelta(minutes=15)
        open_ = price
        close = price - 1.15
        candles.append(candle(stamp, open_, open_ + 0.1, close - 1.4, close, 7000))
        price = close
    stamp += timedelta(minutes=15)
    candles.append(candle(stamp, price, price + 1.8, price - 0.1, price + 1.5, 18000))
    return candles, impulse_high


def test_nse_equity_universe_includes_mangalam_cement():
    stocks = load_universe("nse_eq")
    assert len(stocks) > 2000
    assert any(stock.symbol == "MANGLMCEM" for stock in stocks)
    assert any(stock.symbol == "RELIANCE" for stock in stocks)


def test_detects_buying_momentum_then_nine_ema_pullback():
    candles, _impulse_high = _valid_setup()
    hit = detect_ema9_pullback(candles, _hour_trend())
    assert hit is not None
    assert hit.score >= 72
    assert hit.pullback_low < hit.last_close
    assert hit.last_close > hit.ema9 > hit.ema20
    assert hit.confirm_volume_ratio >= 1.4
    setup = Ema9Setup("TEST", "Test Ltd", hit).to_dict()
    assert setup["risk"]["stop"] < setup["risk"]["entry"] < setup["risk"]["target1"] < setup["risk"]["target2"]
    assert setup["risk"]["rr_target1"] == 1.5
    assert setup["nse_chart_url"] == "https://charting.nseindia.in/?symbol=TEST-EQ&interval=15"
    assert setup["reasons"]


def test_price_near_ema9_without_buying_impulse_is_rejected():
    candles = [
        candle(item.ts, item.open, item.high, item.low, item.close, 8000)
        for item in rising_series(48, SESSION_START, 15, start_price=200)
    ]
    assert detect_ema9_pullback(candles, _hour_trend()) is None


def test_pullback_that_loses_ema20_is_rejected():
    candles, _impulse_high = _valid_setup()
    broken = candles[:-1]
    last = broken[-1]
    broken[-1] = candle(last.ts, last.open, last.high, last.low - 8, last.close - 8, last.volume)
    stamp = last.ts + timedelta(minutes=15)
    broken.append(candle(stamp, last.close - 8, last.close - 6.5, last.close - 8.2, last.close - 6.8, 3600))
    assert detect_ema9_pullback(broken, _hour_trend()) is None


def test_bounce_without_volume_is_rejected():
    candles, _impulse_high = _valid_setup()
    quiet = candles[:-1]
    last = candles[-1]
    quiet.append(candle(last.ts, last.open, last.high, last.low, last.close, 500))
    assert detect_ema9_pullback(quiet, _hour_trend()) is None
