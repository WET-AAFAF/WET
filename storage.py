"""CSV input and output. File layouts are unchanged from the original scripts."""
from __future__ import annotations

import csv
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

from model import Day, StatusRow

PROXY_FIELDS = ("drains", "urban", "storm", "rural_ec", "rural_ie", "visitor", "inact_ec", "inact_ie")
PROXY_HEADER = ["Date", "Drains", "Urban", "Storm", "Rural EC", "Rural IE",
                "Recreation", "EC Active", "IE Active"]
UTC = timezone.utc
STATUS_HEADER = ["Date", "EC 95th", "EC 90th", "EC Status", "IE 95th", "IE 90th",
                 "IE Status", "Overall Status", "Storm Status"]


def _open_rows(path):
    """Data rows of a CSV with a header row; empty if the file does not exist."""
    try:
        f = open(path, newline="")
    except FileNotFoundError:
        return
    with f:
        reader = csv.reader(f)
        next(reader, None)
        for row in reader:
            if row:
                yield row


def read_proxies(path) -> dict[date, dict[str, float]]:
    return {date.fromisoformat(row[0]): {name: float(row[i + 1]) for i, name in enumerate(PROXY_FIELDS)}
            for row in _open_rows(path)}


def read_measurements(path) -> dict[date, dict[str, int]]:
    """Lab measurements; blank or zero values mean "not measured"."""
    out: dict[date, dict[str, int]] = {}
    for row in _open_rows(path):
        try:
            day = datetime.strptime(row[0], "%d-%b-%y").date()
            ecoli, ie = int(row[1]), int(row[2])
        except (ValueError, IndexError):
            continue
        out[day] = {k: v for k, v in (("ecoli", ecoli), ("ie", ie)) if v > 0}
    return out


def write_proxies(path, days: list[Day]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(PROXY_HEADER)
        for d in days:
            w.writerow([d.date, round(d.drains, 4), round(d.urban, 4), int(round(d.storm, 0)),
                        round(d.rural_ec, 4), round(d.rural_ie, 4), round(d.visitor, 4),
                        round(d.inact_ec, 4), round(d.inact_ie, 4)])


def write_cfu(path, label: str, days: list[Day], loads: list[float], reported: list[float]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date", f"{label} Load", f"{label} Cumulative"])
        for d, load, cum in zip(days, loads, reported):
            w.writerow([d.date, int(round(load, 0)), int(round(cum, 0))])


def write_status(path, days: list[Day], rows: list[StatusRow | None]) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(STATUS_HEADER)
        for d, r in zip(days, rows):
            if r is not None:
                w.writerow([d.date, int(round(r.ec95, 0)), int(round(r.ec90, 0)), r.ec,
                            int(round(r.ie95, 0)), int(round(r.ie90, 0)), r.ie, r.overall, r.storm])


def atomic_write(path, text: str) -> None:
    """Write via a temp file so a reader never sees a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def write_message(path, text: str) -> None:
    atomic_write(path, text)


def write_summary(path, summary: dict) -> None:
    atomic_write(path, json.dumps(summary, indent=2))


def read_summary(path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


_STORM_TIME = "%Y-%m-%dT%H:%M:%S.%fZ"


def read_overflow_events(path) -> list[tuple[datetime, datetime]]:
    """Start/Stop rows -> [(start, stop)] as UTC-aware datetimes. Unpaired rows are ignored."""
    events: list[tuple[datetime, datetime]] = []
    try:
        f = open(path, newline="")
    except FileNotFoundError:
        return events
    pending = None
    with f:
        for row in csv.reader(f):
            if len(row) < 5:
                continue
            if row[3] == "Start":
                pending = datetime.strptime(row[4], _STORM_TIME).replace(tzinfo=UTC)
            elif row[3] == "Stop" and pending is not None:
                events.append((pending, datetime.strptime(row[4], _STORM_TIME).replace(tzinfo=UTC)))
                pending = None
    return events
