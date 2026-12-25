"""Stay awake through one half of the NSE session and scan completed 15-minute candles."""

from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path

from .hours import IST, is_trading_day, now_ist, session_bounds
from .__main__ import cmd_scan


def session_stop(now: datetime) -> datetime:
    local = now.astimezone(IST)
    _, close = session_bounds(local.date())
    midday = local.replace(hour=12, minute=25, second=0, microsecond=0)
    if local < midday:
        return midday
    return close + timedelta(minutes=10)


def next_scan_time(now: datetime) -> datetime:
    """A few seconds after the next 15-minute candle close."""
    local = now.astimezone(IST)
    minute = (local.minute // 15) * 15
    slot = local.replace(minute=minute, second=0, microsecond=0)
    close = slot + timedelta(minutes=15)
    if local >= close:
        close += timedelta(minutes=15)
    return close + timedelta(seconds=20)


def run_session(output: Path = Path("output/latest.json")) -> int:
    now = now_ist()
    if not is_trading_day(now.date()):
        print(f"{now.date().isoformat()} is not an NSE trading day.")
        return 0

    stop = session_stop(now)
    print(f"Session scan until {stop.isoformat()}")
    # Scan immediately if a candle has already completed, then wait for the next close.
    cmd_scan("nifty50", now, None, output)

    while True:
        now = now_ist()
        if now >= stop:
            print("Session window finished.")
            return 0
        wake = next_scan_time(now)
        if wake >= stop:
            sleep_for = max(0.0, (stop - now).total_seconds())
            time.sleep(sleep_for)
            print("Session window finished.")
            return 0
        sleep_for = max(0.0, (wake - now).total_seconds())
        print(f"Next scan at {wake.isoformat()}")
        time.sleep(sleep_for)
        cmd_scan("nifty50", now_ist(), None, output)


def main() -> int:
    return run_session()


if __name__ == "__main__":
    raise SystemExit(main())
