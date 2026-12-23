"""Offline checks for the recent-summary box and spill status.  Run:  python test_report.py"""
from datetime import date, datetime, timedelta, timezone
import json

import config as cfg
import report
from report import Row

UTC = timezone.utc
CONTENT = json.load(open(cfg.CONTENT_JSON, encoding="utf-8"))
TODAY = date(2026, 12, 21)


def rows(n, last=TODAY - timedelta(1), statuses=("EXCELLENT", "GOOD")):
    return [Row(last - timedelta(n - 1 - i), 50, 40, "EXCELLENT", 20, 15, "EXCELLENT",
                statuses[i % len(statuses)]) for i in range(n)]


def fresh(**kw):
    s = {"generated_at": datetime.now(UTC).isoformat(timespec="seconds"), "spill_status_ok": True,
         "spilling_now": False}
    s.update(kw)
    return s


def test_duration():
    f = report.fmt_duration
    assert f(timedelta(seconds=20)) == "less than a minute"
    assert f(timedelta(minutes=1)) == "1 minute"
    assert f(timedelta(hours=3, minutes=20)) == "3 hours 20 minutes"
    assert f(timedelta(days=1, hours=4, minutes=9)) == "1 day 4 hours"
    assert f(timedelta(days=2)) == "2 days"


def test_recent_summary_order_and_count():
    html = report.render_recent_summary(CONTENT, rows(30), TODAY, 7)
    assert html.count("border-top:1px solid") == 7
    first = report.fmt_day(TODAY - timedelta(1))          # yesterday first
    last = report.fmt_day(TODAY - timedelta(7))
    assert html.index(first) < html.index(last)
    assert report.fmt_day(TODAY) not in html


def test_recent_summary_never_includes_today_and_flags_lateness():
    data = rows(10, last=TODAY - timedelta(3))
    html = report.render_recent_summary(CONTENT, data, TODAY, 7)
    assert 'role="alert"' in html                          # newest day is not yesterday
    assert "No modelled" in report.render_recent_summary(CONTENT, [], TODAY, 7)
    assert report.fmt_day(TODAY) not in report.render_recent_summary(CONTENT, rows(10, last=TODAY), TODAY, 7)


def test_spill_states():
    ev = [(datetime(2026, 12, 1, 8, 0, tzinfo=UTC), datetime(2026, 12, 1, 11, 30, tzinfo=UTC)),
          (datetime(2026, 12, 10, 8, 0, tzinfo=UTC), datetime(2026, 12, 10, 8, 40, tzinfo=UTC))]
    now = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
    # clear: shows the most recent completed spill and its duration
    info = report.spill_info(fresh(), ev)
    html = report.render_spill_status(CONTENT, info, True)
    assert info.state == "clear" and "NOT SPILLING" in html and "40 minutes" in html
    assert "10 December 2026" in html and " ago" not in html          # absolute times only
    # spilling now: start time and elapsed
    start = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
    info = report.spill_info(fresh(spilling_now=True, spill_start=start.isoformat()), ev)
    html = report.render_spill_status(CONTENT, info, True)
    assert info.state == "spilling" and "SPILLING NOW" in html
    assert "21 December 2026 at 09:00" in html and " ago" not in html
    assert "10 December 2026" in html                                 # the previous spill is shown
    # unknown if the overflow status could not be read, or the summary is stale / missing
    for summary in (fresh(spill_status_ok=False), fresh(generated_at="2026-12-01T00:00:00+00:00"), {}):
        info = report.spill_info(summary, ev)
        html = report.render_spill_status(CONTENT, info, True)
        assert info.state == "unknown" and "STATUS UNAVAILABLE" in html and "NOT SPILLING" not in html
    # no events at all
    assert "No spills are recorded" in report.render_spill_status(CONTENT, report.spill_info(fresh(), []), True)
    assert "not currently available" in report.render_spill_status(CONTENT, report.spill_info(fresh(), []), False)


def test_page_order_and_graph_window():
    # spill status sits between the forecast table and the graphs
    page = report.render_page(CONTENT, "HEADLINE", "FORECAST_TABLE", "SPILL_BOX", "GRAPHS", "HISTORY",
                              date(2026, 1, 5))
    assert page.index("FORECAST_TABLE") < page.index("SPILL_BOX") < page.index("GRAPHS")
    assert "5 January 2026" in page          # intro states the first plotted day
    # only the latest GRAPH_DAYS rows are plotted
    seen = []
    original, report.draw_chart = report.draw_chart, lambda path, title, obs, fc, th, kind: seen.append(len(obs))
    old_days, old_dir = cfg.GRAPH_DAYS, cfg.REPORT_DIR
    try:
        import tempfile
        from pathlib import Path
        cfg.REPORT_DIR = Path(tempfile.mkdtemp())
        cfg.GRAPH_DAYS = 365
        report.draw_charts(CONTENT, rows(500), [])
        report.draw_charts(CONTENT, rows(100), [])
        assert seen == [365] * 4 + [100] * 4, seen
    finally:
        report.draw_chart, cfg.GRAPH_DAYS, cfg.REPORT_DIR = original, old_days, old_dir


def test_forecast_box_matches_recent_box_style():
    today = TODAY
    fc = [Row(today + timedelta(i), 50, 40, "EXCELLENT", 20, 15, "EXCELLENT", st)
          for i, st in enumerate(("GOOD", "POOR", "SPILLING", "EXCELLENT"))]
    box = report.render_forecast_box(CONTENT, fc, today)
    recent = report.render_recent_summary(CONTENT, rows(7), today, 7)
    assert box.startswith(f'<div style="{report.CARD}">') and recent.startswith(f'<div style="{report.CARD}">')
    assert box.count("border-top:1px solid") == 4
    assert box.index(report.fmt_day(today)) < box.index(report.fmt_day(today + timedelta(3)))   # soonest first
    assert f"{report.fmt_day(today)} (today)" in box and "(today)" not in box.split("(today)", 1)[1]
    assert 'role="alert"' in report.render_forecast_box(CONTENT, [], today)                    # empty: banner
    assert report.render_forecast(CONTENT, fc, False, today) == box                              # status-only = box
    assert "<table" in report.render_forecast(CONTENT, fc, True, today)                          # detail stays a table


def test_checked_time_is_shown_only_when_a_status_was_read():
    now = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
    checked = datetime(2026, 12, 21, 11, 45, tzinfo=UTC)
    for summary, expect in ((fresh(), True), (fresh(spilling_now=True, spill_start=checked.isoformat()), True),
                            (fresh(spill_status_ok=False), False), ({}, False)):
        info = report.spill_info(summary, [])
        html = report.render_spill_status(CONTENT, info, True, checked=checked)
        assert ("Last checked: Monday 21 December 2026 at 11:45" in html) == expect, info.state
    assert "Last checked" not in report.render_spill_status(CONTENT, report.spill_info(fresh(), []), True)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
