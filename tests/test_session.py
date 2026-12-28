from datetime import datetime, timedelta

from bullish_scanner import session
from bullish_scanner.hours import IST
from bullish_scanner.session import first_scan_time, in_session_window, next_scan_time, session_stop


def at(hour, minute, second=0, day=28):
    return datetime(2026, 12, day, hour, minute, second, tzinfo=IST)


def test_afternoon_job_runs_until_after_the_close():
    assert session_stop(at(11, 0)) == at(15, 40)


def test_morning_job_stops_at_its_runtime_cap():
    assert session_stop(at(8, 37)) == at(13, 37)


def test_first_scan_waits_for_the_opening_candle():
    assert first_scan_time(at(8, 37)) == at(9, 30, 20)


def test_next_scan_waits_for_the_candle_close():
    assert next_scan_time(at(10, 16)) == at(10, 30, 20)
    assert next_scan_time(at(10, 30, 20)) == at(10, 45, 20)
    assert next_scan_time(at(10, 30, 5)) == at(10, 30, 20)


def test_session_window():
    assert in_session_window(at(8, 37))
    assert in_session_window(at(15, 35))
    assert not in_session_window(at(15, 45))
    assert not in_session_window(at(10, 0, day=25))


def fake_clock(monkeypatch, start, scan_minutes=2):
    clock = {"now": start}
    scans = []
    handoffs = []

    def scan(now, output):
        scans.append(now)
        clock["now"] = now + timedelta(minutes=scan_minutes)

    def sleep_until(moment):
        clock["now"] = max(clock["now"], moment)

    monkeypatch.setattr(session, "now_ist", lambda: clock["now"])
    monkeypatch.setattr(session, "scan_and_publish", scan)
    monkeypatch.setattr(session, "_sleep_until", sleep_until)
    monkeypatch.setattr(session, "hand_off", lambda: handoffs.append(clock["now"]))
    return scans, handoffs


def test_session_scans_every_candle_through_the_close(monkeypatch, tmp_path):
    scans, handoffs = fake_clock(monkeypatch, at(14, 50))
    session.run_session(tmp_path / "latest.json", event="schedule")
    assert scans == [at(14, 50), at(15, 0, 20), at(15, 15, 20), at(15, 30, 20)]
    assert handoffs == []


def test_long_session_hands_off(monkeypatch, tmp_path):
    scans, handoffs = fake_clock(monkeypatch, at(8, 37))
    session.run_session(tmp_path / "latest.json", event="schedule")
    assert scans[0] == at(9, 30, 20)
    assert scans[-1] == at(13, 30, 20)
    assert len(handoffs) == 1


def test_slow_scan_starts_the_next_one_immediately(monkeypatch, tmp_path):
    scans, _ = fake_clock(monkeypatch, at(15, 0, 20), scan_minutes=20)
    session.run_session(tmp_path / "latest.json", event="schedule")
    assert scans == [at(15, 0, 20), at(15, 20, 20), at(15, 40, 20)]


def test_scheduled_run_outside_hours_does_nothing(monkeypatch, tmp_path):
    scans, _ = fake_clock(monkeypatch, at(18, 0))
    session.run_session(tmp_path / "latest.json", event="schedule")
    assert scans == []
    session.run_session(tmp_path / "latest.json", event="workflow_dispatch")
    assert scans == [at(18, 0)]


def test_failed_scan_does_not_publish(monkeypatch, tmp_path):
    output = tmp_path / "latest.json"
    output.write_text("{}")
    published = []

    def boom(*args):
        raise RuntimeError("network down")

    monkeypatch.setattr(session, "cmd_scan", boom)
    monkeypatch.setattr(session, "publish_scan", published.append)
    session.scan_and_publish(at(10, 0), output)
    assert published == []
