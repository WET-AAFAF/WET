"""Offline checks for stormlog.py.  Run:  python test_stormlog.py"""
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config as cfg
import sources
import storage
import stormlog
from sources import SpillState

UTC = timezone.utc
GAP = cfg.STORM_MERGE_GAP
cfg.REPORT_DIR = Path(tempfile.mkdtemp())    # never write into the real report folder
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


def t(day, hour=0, minute=0, second=0):
    return datetime(2026, 12, day, hour, minute, second, tzinfo=UTC)


def tmp(name="log.csv"):
    return Path(tempfile.mkdtemp()) / name


def test_normalise():
    # overlap, near-duplicate starts, and a small gap all collapse to one event
    events = [(t(1, 8), t(1, 10)), (t(1, 8, 0, 5), t(1, 9)), (t(1, 10, 5), t(1, 11)), (t(5, 8), t(5, 9))]
    assert stormlog.normalise(events, GAP) == [(t(1, 8), t(1, 11)), (t(5, 8), t(5, 9))]
    # genuinely separate spills stay separate
    far = [(t(1, 8), t(1, 9)), (t(1, 12), t(1, 13))]
    assert stormlog.normalise(far, GAP) == far


def test_new_spill_then_continuing_then_finished_makes_one_event():
    log = []
    log = stormlog.apply_observation(log, SpillState("Spill", t(20, 9), None, None), t(20, 9, 30), GAP)
    assert log == [(t(20, 9), t(20, 9, 30))]                                     # new spill
    log = stormlog.apply_observation(log, SpillState("Spill", t(20, 9), None, None), t(20, 12, 30), GAP)
    assert log == [(t(20, 9), t(20, 12, 30))]                                    # extended, not duplicated
    # it ended at 13:10; the feed's start differs from StatusStart by a few seconds
    done = SpillState("Not Spilling", t(20, 13, 10), t(20, 8, 59, 56), t(20, 13, 10))
    log = stormlog.apply_observation(log, done, t(20, 15, 30), GAP)
    assert log == [(t(20, 8, 59, 56), t(20, 13, 10))]                            # ONE event, exact times


def test_nothing_to_record():
    assert stormlog.apply_observation([], SpillState("Not Spilling", t(1), None, None), NOW, GAP) == []
    existing = [(t(3, 8), t(3, 9))]
    same = SpillState("Not Spilling", t(3, 9), t(3, 8), t(3, 9))
    assert stormlog.apply_observation(existing, same, NOW, GAP) == existing


def test_recovers_a_spill_missed_before_the_current_one():
    obs = SpillState("Spill", t(20, 16), t(20, 8), t(20, 10))   # an earlier event ended at 10:00
    log = stormlog.apply_observation([], obs, t(20, 17), GAP)
    assert log == [(t(20, 8), t(20, 10)), (t(20, 16), t(20, 17))]


def test_spill_without_start_time_is_an_error():
    try:
        stormlog.apply_observation([], SpillState("Spill", None, None, None), NOW, GAP)
        assert False, "should have raised"
    except stormlog.StormLogError:
        pass


def test_events_are_never_shortened():
    old = [(t(1, 8), t(1, 12))]
    stale = SpillState("Not Spilling", t(1, 11), t(1, 8), t(1, 11))   # feed lags: ends earlier than we saw
    new = stormlog.apply_observation(old, stale, NOW, GAP)
    assert new == old and stormlog.covers(new, old)
    assert not stormlog.covers([(t(1, 8), t(1, 11))], old)


def test_from_ms_handles_nulls():
    assert sources._from_ms(None) is None and sources._from_ms("") is None and sources._from_ms(0) is None
    assert sources._from_ms(1766318400123) == datetime(2025, 12, 21, 12, 0, 0, 123000, tzinfo=UTC)


def test_roundtrip_and_layout():
    path = tmp()
    events = [(t(1, 8, 0, 0), t(1, 9, 30, 15)), (t(5, 8), t(5, 8, 40))]
    storage.write_overflow_events(path, events)
    assert storage.read_overflow_events(path, strict=True) == events
    first = open(path, newline="").readline()
    assert first.startswith("UU-UUP00114,Ambleside WWTW,River Rothay,Start,2026-12-01T08:00:00.000000Z,\"01/12/2026, 08:00:00\"")


def test_strict_reader_refuses_what_it_does_not_understand():
    good = ("UU-UUP00114,Ambleside WWTW,River Rothay,Start,2026-12-01T08:00:00.000000Z,x\n"
            "UU-UUP00114,Ambleside WWTW,River Rothay,Stop,2026-12-01T09:00:00.000000Z,x\n")
    cases = {
        "header row": "id,name,water,Event,Time\n" + good,
        "odd row in the middle": good + "note,,,Comment,hello\n" + good,
        "start with no stop": good + good.splitlines()[0] + "\n",
        "bad timestamp": good.replace("2026-12-01T09:00:00.000000Z", "not-a-time"),
    }
    for name, text in cases.items():
        path = tmp()
        path.write_text(text)
        try:
            storage.read_overflow_events(path, strict=True)
            assert False, f"strict read accepted: {name}"
        except storage.LogFormatError:
            pass
        storage.read_overflow_events(path)     # the lenient reader (reports) must never raise
    path = tmp()
    path.write_text(good + "\n\n" + good.replace("12-01", "12-05"))      # blank lines are fine
    assert len(storage.read_overflow_events(path, strict=True)) == 2


def test_update_log_end_to_end():
    path = tmp()
    fetch = lambda: SpillState("Spill", t(21, 9), None, None)  # noqa: E731
    try:                                                         # missing file: refuse unless --init
        stormlog.update_log(path, fetch, NOW)
        assert False
    except stormlog.StormLogError:
        pass
    assert not path.exists()
    assert "updated log (1 events, +1)" in stormlog.update_log(path, fetch, NOW, init=True)
    before = path.read_bytes()
    assert "log unchanged" in stormlog.update_log(path, lambda: SpillState("Not Spilling", None, None, None), NOW)
    assert path.read_bytes() == before
    # dry run writes nothing
    later = NOW + timedelta(hours=3)
    assert "would update log" in stormlog.update_log(path, fetch, later, dry_run=True)
    assert path.read_bytes() == before
    assert "updated log (1 events, +0)" in stormlog.update_log(path, fetch, later)    # extended, not added


def test_update_log_leaves_a_damaged_log_untouched():
    path = tmp()
    path.write_text("UU,A,B,Start,2026-12-01T08:00:00.000000Z,x\nUU,A,B,Stop,2026-12-01T09:00:00.000000Z,x\n"
                    "this is not a log row\n")
    before = path.read_bytes()
    try:
        stormlog.update_log(path, lambda: SpillState("Spill", t(21, 9), None, None), NOW)
        assert False
    except storage.LogFormatError:
        pass
    assert path.read_bytes() == before


def test_guard_blocks_a_write_that_would_lose_time():
    path = tmp()
    storage.write_overflow_events(path, [(t(1, 8), t(1, 12))])
    before = path.read_bytes()
    original = stormlog.apply_observation
    stormlog.apply_observation = lambda events, obs, now, gap: []      # simulate a bug
    try:
        stormlog.update_log(path, lambda: SpillState("Not Spilling", None, None, None), NOW)
        assert False
    except stormlog.StormLogError:
        pass
    finally:
        stormlog.apply_observation = original
    assert path.read_bytes() == before


def _page_text(path):
    import re
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", Path(path).read_text())).strip()


def _without_checked(text):
    import re
    return re.sub(r"Last checked:[^.]*\.", "", text)


def test_page_is_rewritten_every_run_with_a_fresh_checked_time():
    log, page = tmp(), tmp("spill_status.html")
    run = lambda obs, now: stormlog.update_log(log, lambda: obs, now, init=True, page_path=page)  # noqa: E731
    # 1. a spill starts: page created, stamped with the time of the check
    spilling = SpillState("Spill", t(21, 9), None, None)
    run(spilling, t(21, 9, 30))
    text = _page_text(page)
    assert "SPILLING NOW" in text and "started on Monday 21 December 2026 at 09:00" in text
    assert "Last checked: Monday 21 December 2026 at 09:30" in text
    # 2. still spilling 3h later: rewritten, only the checked time differs
    before = page.read_bytes()
    msg = run(spilling, t(21, 12, 30))
    after = page.read_bytes()
    assert before != after and "updated spill_status.html" in msg
    assert "Last checked: Monday 21 December 2026 at 12:30" in _page_text(page)
    assert _without_checked(before.decode()) == _without_checked(after.decode())
    # 3. the spill ends: page flips to NOT SPILLING with the finished spill's duration
    done = SpillState("Not Spilling", t(21, 17), t(21, 9), t(21, 16, 30))
    run(done, t(21, 18))
    text = _page_text(page)
    assert "NOT SPILLING" in text and "7 hours 30 minutes" in text and "SPILLING NOW" not in text
    assert "Last checked: Monday 21 December 2026 at 18:00" in text
    # 4. days of nothing happening: the status text is unchanged but the file still updates
    quiet_before = page.read_bytes()
    run(done, t(25, 12))
    assert page.read_bytes() != quiet_before
    assert _without_checked(page.read_text()) == _without_checked(quiet_before.decode())
    assert "Last checked: Friday 25 December 2026 at 12:00" in _page_text(page)
    # 5. a new spill starts: page flips back, and shows the previous one
    again = SpillState("Spill", t(26, 3), t(21, 9), t(21, 16, 30))
    run(again, t(26, 3, 20))
    text = _page_text(page)
    assert "SPILLING NOW" in text and "26 December 2026 at 03:00" in text and "previous spill" in text


def test_dry_run_writes_no_page():
    log, page = tmp(), tmp("spill_status.html")
    msg = stormlog.update_log(log, lambda: SpillState("Spill", t(21, 9), None, None), NOW,
                              dry_run=True, init=True, page_path=page)
    assert "would update spill_status.html" in msg and not page.exists() and not log.exists()


def test_page_is_identical_to_the_one_report_py_writes():
    """Two writers, one file: they must agree, or the file would flip every time either runs."""
    import report
    content = json.load(open(cfg.CONTENT_JSON, encoding="utf-8"))
    events = [(t(10, 8), t(10, 9)), (t(21, 9), t(21, 12))]        # a past spill + the one in progress
    for obs, summary in (
        (SpillState("Spill", t(21, 9), None, None),
         {"spilling_now": True, "spill_start": t(21, 9).isoformat()}),
        (SpillState("Not Spilling", None, t(21, 9), t(21, 12)), {"spilling_now": False}),
    ):
        summary.update(generated_at=datetime.now(UTC).isoformat(timespec="seconds"), spill_status_ok=True)
        checked = datetime.fromisoformat(summary["generated_at"])
        via_report = report.render_spill_status(content, report.spill_info(summary, events), True,
                                                checked=checked)
        assert stormlog.spill_page(events, obs, checked=checked) == via_report
        assert "Last checked" in via_report


def test_stormlog_does_not_need_matplotlib():
    code = "import sys; sys.modules['matplotlib'] = None; import report, stormlog"
    result = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parent,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
