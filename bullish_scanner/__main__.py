from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from .candles import latest_expected_bar
from .ema import latest_ema
from .ema9_pullback import scan_ema9_pullbacks
from .hours import IST, is_session_time, is_trading_day, load_holidays, now_ist
from .pullback import scan_pullbacks
from .scan import scan_universe
from .universe import load_universe
from .yahoo import YahooCandles

MAX_FAILURE_SHARE = 0.25


def _parse_now(value: str | None) -> datetime:
    if not value:
        return now_ist()
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=IST)
    return parsed.astimezone(IST)


def cmd_ema(symbol: str, now: datetime) -> int:
    stock_symbol = symbol.upper().removesuffix(".NS")
    source = YahooCandles()
    yahoo_symbol = f"{stock_symbol}.NS"
    candles_15 = source.completed(yahoo_symbol, "15m", "1mo", now, 15)
    candles_60 = source.completed(yahoo_symbol, "60m", "3mo", now, 60)
    ema15 = latest_ema(candles_15)
    ema60 = latest_ema(candles_60)
    print(f"{stock_symbol} as of {now.isoformat()}")
    print(f"15m completed candles: {len(candles_15)}")
    if candles_15:
        last = candles_15[-1]
        print(f"last 15m: {last.ts.isoformat()} close {last.close:.2f} volume {last.volume:.0f}")
    if ema15:
        print(f"15m EMA9 {ema15.ema9:.2f}  EMA20 {ema15.ema20:.2f}")
    print(f"1h completed candles: {len(candles_60)}")
    if candles_60:
        last = candles_60[-1]
        print(f"last 1h: {last.ts.isoformat()} close {last.close:.2f}")
    if ema60:
        print(f"1h EMA9 {ema60.ema9:.2f}  EMA20 {ema60.ema20:.2f}")
    return 0


def cmd_scan(universe: str, now: datetime, limit: int | None, output: Path | None) -> int:
    stocks = load_universe(universe)
    if limit is not None:
        stocks = stocks[:limit]
    if not is_trading_day(now.date()):
        print(f"{now.date().isoformat()} is not an NSE trading day. Scanning the latest completed candles.")
    started = time.monotonic()
    source = YahooCandles()
    try:
        result = scan_universe(stocks, now, source)
        pullbacks = scan_pullbacks(load_universe("nifty200"), now, source)
        ema9_pullbacks = scan_ema9_pullbacks(load_universe("nse_eq"), now, source)
    finally:
        source.close()
    duration = round(time.monotonic() - started, 1)
    print(f"Scanned {result.scanned} stocks at {now.isoformat()} in {duration}s")
    if result.failed:
        print("Data failed: " + ", ".join(result.failed))
    if not result.setups:
        print("No bullish momentum setup passed every rule.")
    for setup in result.setups:
        risk = setup.risk
        print(
            f"{setup.symbol:12} {setup.score:3} {setup.label:22} "
            f"entry {risk.entry:.2f}  SL {risk.stop:.2f}  "
            f"T1 {risk.target1:.2f}  T2 {risk.target2:.2f}  "
            f"R:R {risk.rr_target1:.1f}/{risk.rr_target2:.1f}"
        )
    print(f"Upside pullback breakouts: {len(pullbacks.setups)} of {pullbacks.scanned}")
    if pullbacks.failed:
        print("Pullback data failed: " + ", ".join(pullbacks.failed))
    for setup in pullbacks.setups:
        hit = setup.hit
        extra = f" and {setup.also_timeframe}" if setup.also_timeframe else ""
        print(
            f"{setup.symbol:12} {hit.timeframe}{extra:8} "
            f"pullback {hit.pullback_low:.2f}  breakout {hit.breakout_close:.2f}  "
            f"thrust {hit.thrust_pct:.2f}%  last {hit.last_close:.2f}"
        )
    print(f"9 EMA pullbacks: {len(ema9_pullbacks.setups)} of {ema9_pullbacks.scanned}")
    if ema9_pullbacks.failed:
        print("9 EMA data failed: " + ", ".join(ema9_pullbacks.failed))
    if not ema9_pullbacks.setups:
        print("No valid 9 EMA pullback setup is available.")
    for setup in ema9_pullbacks.setups:
        hit = setup.hit
        risk = setup.to_dict()["risk"]
        print(
            f"{setup.symbol:12} {hit.score:3} "
            f"entry {risk['entry']:.2f}  SL {risk['stop']:.2f}  "
            f"T1 {risk['target1']:.2f}  T2 {risk['target2']:.2f}  "
            f"R:R {risk['rr_target1']:.1f}/{risk['rr_target2']:.1f}"
        )
    total = result.scanned + pullbacks.scanned + ema9_pullbacks.scanned
    failures = len(result.failed) + len(pullbacks.failed) + len(ema9_pullbacks.failed)
    if output and total and failures / total > MAX_FAILURE_SHARE:
        print(f"{failures} of {total} stocks had no data. Keeping the previous result in {output}.")
        return 1
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        candle_time = latest_expected_bar(now)
        payload = {
            "as_of": now.isoformat(),
            "candle_time": candle_time.isoformat() if candle_time else None,
            "duration_sec": duration,
            "holidays": sorted(day.isoformat() for day in load_holidays() if day >= now.date()),
            "universe": universe,
            "trading_day": is_trading_day(now.date()),
            "market_open": is_session_time(now),
            "scanned": result.scanned,
            "failed": list(result.failed),
            "setups": [setup.to_dict() for setup in result.setups],
            "pullback": {
                "universe": "nifty200",
                "scanned": pullbacks.scanned,
                "failed": list(pullbacks.failed),
                "setups": [setup.to_dict() for setup in pullbacks.setups],
            },
            "ema9_pullback": {
                "universe": "nse_eq",
                "scanned": ema9_pullbacks.scanned,
                "failed": list(ema9_pullbacks.failed),
                "setups": [setup.to_dict() for setup in ema9_pullbacks.setups],
            },
        }
        output.write_text(json.dumps(payload, separators=(",", ":")))
        print(f"Wrote {output}")
    return 0 if not result.failed and not pullbacks.failed and not ema9_pullbacks.failed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NSE bullish momentum scanner")
    sub = parser.add_subparsers(dest="command", required=True)

    ema_parser = sub.add_parser("ema", help="Show EMA 9 and EMA 20 for one stock")
    ema_parser.add_argument("symbol")
    ema_parser.add_argument("--now", help="ISO timestamp in IST, for a completed-candle check")

    scan_parser = sub.add_parser("scan", help="Scan the stock universe")
    scan_parser.add_argument("--universe", default="nifty50")
    scan_parser.add_argument("--limit", type=int, help="Scan only the first N symbols")
    scan_parser.add_argument("--now", help="ISO timestamp in IST")
    scan_parser.add_argument("--output", type=Path, help="Write JSON results")

    args = parser.parse_args(argv)
    now = _parse_now(getattr(args, "now", None))
    if args.command == "ema":
        return cmd_ema(args.symbol, now)
    return cmd_scan(args.universe, now, args.limit, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
