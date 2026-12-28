from datetime import timedelta

from bullish_scanner.risk import build_risk
from bullish_scanner.scan import evaluate_stock
from bullish_scanner.universe import Stock, load_universe
from tests.helpers import SESSION_START, candle, rising_series


def test_nifty50_universe_has_fifty_symbols():
    stocks = load_universe("nifty50")
    assert len(stocks) == 50
    assert any(stock.symbol == "M&M" for stock in stocks)
    assert any(stock.symbol == "RELIANCE" for stock in stocks)


def test_evaluate_stock_returns_a_scored_setup():
    # Lift the prior trend so EMA 9 stays above EMA 20 into the signal candle.
    trend = rising_series(25, SESSION_START, 15, start_price=90)
    signal = candle(
        trend[-1].ts + timedelta(minutes=15),
        trend[-1].close,
        trend[-1].close + 2.2,
        trend[-1].close - 0.05,
        trend[-1].close + 2.1,
        4000,
    )
    candles_15 = trend + [signal]
    candles_60 = rising_series(30, SESSION_START, 60, start_price=80)
    stock = Stock("TEST", "Test Ltd", "Testing")
    setup = evaluate_stock(stock, candles_15, candles_60)
    assert setup is not None
    assert setup.score >= 75
    assert setup.risk.entry == round(signal.close, 2)
    assert setup.risk.stop < setup.risk.entry
    assert setup.risk.target2 > setup.risk.target1 > setup.risk.entry
    assert setup.candles
    payload = setup.to_dict()
    assert payload["chartink_url"] == "https://chartink.com/stocks/test.html"
    assert payload["nse_chart_url"] == "https://charting.nseindia.in/?symbol=TEST-EQ&interval=15"
    assert payload["candles"][-1]["close"] == signal.close
    assert payload["candles"][-1]["ema9"] == round(setup.ema15.ema9, 4)
    assert payload["candles"][-1]["ema20"] == round(setup.ema15.ema20, 4)
    assert payload["resistance"] is not None


def test_chart_links_encode_symbols():
    stock = Stock("M&M", "Mahindra & Mahindra Ltd.", "Automobile")
    trend = rising_series(25, SESSION_START, 15, start_price=90)
    signal = candle(
        trend[-1].ts + timedelta(minutes=15),
        trend[-1].close,
        trend[-1].close + 2.2,
        trend[-1].close - 0.05,
        trend[-1].close + 2.1,
        4000,
    )
    setup = evaluate_stock(stock, trend + [signal], rising_series(30, SESSION_START, 60, start_price=80))
    assert setup is not None
    payload = setup.to_dict()
    assert payload["chartink_url"] == "https://chartink.com/stocks/m%26m.html"
    assert payload["nse_chart_url"] == "https://charting.nseindia.in/?symbol=M%26M-EQ&interval=15"


def test_risk_plan_uses_one_and_a_half_and_two_and_a_half_r():
    from bullish_scanner.models import EmaSnapshot

    signal = candle(SESSION_START, 100, 102, 99, 101.5, 2000)
    plan = build_risk(signal, EmaSnapshot(ema9=100.5, ema20=99.5, close=101.5))
    assert plan is not None
    assert plan.stop == 99
    assert plan.rr_target1 == 1.5
    assert plan.rr_target2 == 2.5


def test_parallel_scan_collects_hits_and_failures():
    from bullish_scanner.scan import scan_parallel
    from bullish_scanner.yahoo import CandleFetchError

    stocks = [Stock(name, name, "") for name in ("A", "B", "C")]

    def check(stock):
        if stock.symbol == "B":
            raise CandleFetchError("down")
        return stock.symbol if stock.symbol == "A" else None

    assert scan_parallel(stocks, check, workers=3) == (["A"], ["B"])
