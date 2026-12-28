"""Stay awake through the NSE session and scan each completed 15-minute candle."""

from __future__ import annotations

import os
import subprocess
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from .__main__ import cmd_scan
from .hours import IST, is_trading_day, now_ist, session_bounds

CANDLE_DELAY = timedelta(seconds=20)
EARLIEST_START = timedelta(minutes=60)
MAX_RUNTIME = timedelta(hours=5)
WORKFLOW = "scanner.yml"


def session_stop(now: datetime) -> datetime:
    """Stop shortly after the close, or earlier so one GitHub job stays under its limit."""
    local = now.astimezone(IST)
    _, close = session_bounds(local.date())
    return min(close + timedelta(minutes=10), local + MAX_RUNTIME)


def first_scan_time(now: datetime) -> datetime:
    local = now.astimezone(IST)
    start, _ = session_bounds(local.date())
    return start + timedelta(minutes=15) + CANDLE_DELAY


def next_scan_time(now: datetime) -> datetime:
    """A few seconds after the next 15-minute candle close."""
    local = now.astimezone(IST)
    slot = local.replace(minute=(local.minute // 15) * 15, second=0, microsecond=0)
    wake = slot + CANDLE_DELAY
    if wake <= local:
        wake += timedelta(minutes=15)
    return wake


def in_session_window(now: datetime) -> bool:
    local = now.astimezone(IST)
    if not is_trading_day(local.date()):
        return False
    start, close = session_bounds(local.date())
    return start - EARLIEST_START <= local < close + timedelta(minutes=10)


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True)


def publish_scan(output: Path, attempts: int = 3) -> bool:
    """Commit the latest scan on top of the newest main so the Vercel page can show it."""
    if os.environ.get("GITHUB_ACTIONS") != "true" or not output.exists():
        return False
    content = output.read_text()
    for attempt in range(attempts):
        try:
            _git("fetch", "origin", "main")
            _git("reset", "--hard", "origin/main")
            output.write_text(content)
            _git("add", str(output))
            if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
                return False
            _git("commit", "-m", "Update latest scan result")
            _git("push", "origin", "HEAD:main")
            return True
        except subprocess.CalledProcessError as exc:
            print(f"Publish attempt {attempt + 1} failed: {exc.stderr.strip()}")
            time.sleep(5 * (attempt + 1))
    output.write_text(content)
    return False


def scan_and_publish(now: datetime, output: Path) -> None:
    before = output.read_text() if output.exists() else None
    try:
        cmd_scan("nifty50", now, None, output)
    except Exception:
        traceback.print_exc()
        return
    if output.exists() and output.read_text() != before:
        publish_scan(output)


def hand_off() -> None:
    """Start the next scanner job when this one reaches its runtime cap before the close."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    result = subprocess.run(["gh", "workflow", "run", WORKFLOW, "--ref", "main"], capture_output=True, text=True)
    if result.returncode:
        print(f"Could not start the next scanner job: {result.stderr.strip()}")


def _sleep_until(moment: datetime) -> None:
    while (delay := (moment - now_ist()).total_seconds()) > 0:
        time.sleep(delay)


def run_session(output: Path = Path("web/latest.json"), event: str | None = None) -> int:
    event = event if event is not None else os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch")
    now = now_ist()
    if not in_session_window(now):
        if event == "workflow_dispatch":
            print(f"{now.isoformat()} is outside the NSE session. Writing the latest completed scan.")
            scan_and_publish(now, output)
        else:
            print(f"{now.isoformat()} is outside the NSE session. Nothing to scan.")
        return 0

    stop = session_stop(now)
    _, close = session_bounds(now.date())
    final_scan = close + CANDLE_DELAY
    print(f"Session scan until {stop.isoformat()}")
    _sleep_until(first_scan_time(now))

    while True:
        started = now_ist()
        scan_and_publish(started, output)
        if started >= final_scan:
            print("Final candle of the session is scanned.")
            return 0
        wake = next_scan_time(started)
        if wake >= stop:
            if stop < close + timedelta(minutes=10):
                print("Runtime cap reached. Handing off to a new scanner job.")
                hand_off()
            return 0
        print(f"Next scan at {wake.isoformat()}")
        _sleep_until(wake)


def main() -> int:
    return run_session()


if __name__ == "__main__":
    raise SystemExit(main())
