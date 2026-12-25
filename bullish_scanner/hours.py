from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
SESSION_OPEN = time(9, 15)
SESSION_CLOSE = time(15, 30)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def now_ist() -> datetime:
    return datetime.now(IST)


def load_holidays(path: Path | None = None) -> set[date]:
    holiday_path = path or DATA_DIR / "holidays.txt"
    holidays: set[date] = set()
    if not holiday_path.exists():
        return holidays
    for raw in holiday_path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            holidays.add(date.fromisoformat(line))
    return holidays


def is_trading_day(day: date, holidays: set[date] | None = None) -> bool:
    closed = holidays if holidays is not None else load_holidays()
    return day.weekday() < 5 and day not in closed


def session_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, SESSION_OPEN, IST)
    end = datetime.combine(day, SESSION_CLOSE, IST)
    return start, end


def is_session_time(moment: datetime) -> bool:
    local = moment.astimezone(IST)
    if not is_trading_day(local.date()):
        return False
    start, end = session_bounds(local.date())
    return start <= local <= end


def bar_close(ts: datetime, minutes: int) -> datetime:
    """When a bar that opened at `ts` is complete. The cash session ends at 15:30."""
    local = ts.astimezone(IST)
    natural = local + timedelta(minutes=minutes)
    _, session_end = session_bounds(local.date())
    return min(natural, session_end)
