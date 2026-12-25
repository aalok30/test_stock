"""Stay awake through one half of the NSE session and scan completed 15-minute candles."""

from __future__ import annotations

import os
import subprocess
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


def publish_scan(output: Path) -> None:
    """Commit the latest scan so the Vercel page can show it during the session."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or not output.exists():
        return
    subprocess.run(["git", "add", str(output)], check=True)
    unchanged = subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0
    if unchanged:
        return
    subprocess.run(["git", "commit", "-m", "Update latest scan result"], check=True)
    subprocess.run(["git", "pull", "--rebase", "origin", "main"], check=True)
    subprocess.run(["git", "push", "origin", "HEAD:main"], check=True)


def scan_and_publish(now: datetime, output: Path) -> None:
    cmd_scan("nifty50", now, None, output)
    publish_scan(output)


def run_session(output: Path = Path("web/latest.json")) -> int:
    now = now_ist()
    if not is_trading_day(now.date()):
        print(f"{now.date().isoformat()} is not an NSE trading day. Writing the latest completed scan.")
        scan_and_publish(now, output)
        return 0

    stop = session_stop(now)
    print(f"Session scan until {stop.isoformat()}")
    # Scan immediately if a candle has already completed, then wait for the next close.
    scan_and_publish(now, output)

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
        scan_and_publish(now_ist(), output)


def main() -> int:
    return run_session()


if __name__ == "__main__":
    raise SystemExit(main())
