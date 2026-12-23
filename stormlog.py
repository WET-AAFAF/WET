"""Keep ambleside_storm.csv - the historic record of storm overflow spills - up to date.

    python stormlog.py             record the overflow's current state
    python stormlog.py --dry-run   show what would change; write nothing
    python stormlog.py --init      start a new log if the file does not exist yet
    python stormlog.py --full-page write spill_status.html as a complete HTML document

Designed for a scheduled GitHub Action (see stormlog.yml). Replaces Stormcheck.py.

It also rewrites spill_status.html on every run, so the "Last checked" time on the page
shows the overflow status really was read. The wording itself uses absolute times only,
so apart from that time it only changes when the status does. report.py writes the same
file (with the time main.py read the status).

Safety rules:
  * The existing log is read strictly: an unrecognised row stops the run instead of being
    silently dropped by the rewrite.
  * Events are only ever merged or extended, never shortened or removed. The new log must
    cover every interval the old one did, or nothing is written.
  * The file is replaced atomically, so a cancelled job cannot leave a truncated log.
  * Any problem exits with status 1, so the Action turns red (and emails you) instead of
    quietly recording nothing.

All times are UTC.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config as cfg
import report          # light to import: matplotlib is only loaded when graphs are drawn
import sources
import storage

log = logging.getLogger("bathing.stormlog")
UTC = timezone.utc

Event = tuple[datetime, datetime]


class StormLogError(Exception):
    pass


def normalise(events: list[Event], gap: timedelta) -> list[Event]:
    """Sort, and merge events that overlap or are less than `gap` apart. A spill recorded
    twice (e.g. start times a few seconds apart) therefore collapses to one event."""
    merged: list[Event] = []
    for start, stop in sorted(events):
        if merged and start <= merged[-1][1] + gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], stop))
        else:
            merged.append((start, stop))
    return merged


def covers(new: list[Event], old: list[Event]) -> bool:
    """True if every old interval lies inside some new event (nothing lost or shortened)."""
    return all(any(n[0] <= o[0] and n[1] >= o[1] for n in new) for o in old)


def apply_observation(events: list[Event], obs: sources.SpillState, now: datetime,
                      gap: timedelta) -> list[Event]:
    """Fold what the overflow feed says right now into the log. Pure: no I/O."""
    found: list[Event] = []
    if obs.state == "Spill":
        start = obs.status_start or obs.latest_start
        if start is None:
            raise StormLogError("the overflow is spilling but no start time was reported")
        found.append((start, max(now, start)))   # in progress: stop = now, extended each run
        # A spill that finished before this one began may have been missed between runs.
        if (obs.latest_start and obs.latest_end
                and obs.latest_start <= obs.latest_end < start):
            found.append((obs.latest_start, obs.latest_end))
    elif obs.latest_start and obs.latest_end:
        if obs.latest_end >= obs.latest_start:
            found.append((obs.latest_start, obs.latest_end))   # the finished event, exact times
        else:
            log.warning("ignoring latest event: it ends (%s) before it starts (%s)",
                        obs.latest_end, obs.latest_start)
    return normalise(list(events) + found, gap)


def spill_page(events: list[Event], obs: sources.SpillState, checked: datetime | None = None,
               full_page: bool = False) -> str:
    """The spill_status.html text for this log and this state, stamped with the time of the
    check. Pure: no I/O besides reading the wording file."""
    spilling = obs.state == "Spill"
    start = (obs.status_start or obs.latest_start) if spilling else None
    with open(cfg.CONTENT_JSON, encoding="utf-8") as f:
        content = json.load(f)
    box = report.render_spill_status(content, report.spill_info_from(spilling, start, events),
                                     history_known=True, checked=checked)
    return report.wrap_document(box, "WET - storm overflow status") if full_page else box


def update_log(path=None, fetch=None, now: datetime | None = None, dry_run: bool = False,
               init: bool = False, full_page: bool = False, page_path=None) -> str:
    path = Path(path or cfg.STORM_CSV)
    page_path = Path(page_path or cfg.REPORT_DIR / "spill_status.html")
    fetch = fetch or sources.fetch_spill_state
    now = now or datetime.now(UTC)

    if path.exists():
        old = storage.read_overflow_events(path, strict=True)
    elif init:
        old = []
    else:
        raise StormLogError(f"{path} not found - refusing to start a new log by accident "
                            f"(use --init if that is what you want)")

    obs = fetch()
    new = apply_observation(old, obs, now, cfg.STORM_MERGE_GAP)
    if not covers(new, old):   # defensive: cannot happen unless the logic above is broken
        raise StormLogError("refusing to write: the update would lose recorded time")

    verb = "would update" if dry_run else "updated"
    log_changed = new != old
    if log_changed and not dry_run:
        storage.write_overflow_events(path, new)

    # Always rewritten: its "Last checked" time is the proof that this run happened.
    page = spill_page(new, obs, checked=now, full_page=full_page)
    if not dry_run:
        storage.atomic_write(page_path, page)

    return "; ".join([
        f"{verb} log ({len(new)} events, {len(new) - len(old):+d})" if log_changed
        else f"log unchanged ({len(old)} events)",
        f"{verb} {page_path.name} (checked {report.fmt_dt(now)})",
        f"overflow state: {obs.state}",
    ])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="show the change, write nothing")
    parser.add_argument("--init", action="store_true", help="create the log if the file is missing")
    parser.add_argument("--full-page", action="store_true", help="write spill_status.html as a complete HTML document")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        log.info(update_log(dry_run=args.dry_run, init=args.init, full_page=args.full_page))
    except (StormLogError, storage.LogFormatError, sources.SourceError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
