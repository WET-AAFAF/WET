"""CSV input and output. File layouts are unchanged from the original scripts."""
from __future__ import annotations

import csv
import io
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

import config as cfg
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
    """Seven significant digits: this file is the model's memory for earlier days, and the
    concentrations are built from sums of these values, so rounding them to 4 decimals made a
    re-run drift by up to 0.5% from a run that computed everything afresh."""
    g = lambda x: f"{x:.7g}"   # noqa: E731
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(PROXY_HEADER)
        for d in days:
            w.writerow([d.date, g(d.drains), g(d.urban), g(d.storm), g(d.rural_ec), g(d.rural_ie),
                        g(d.visitor), g(d.inact_ec), g(d.inact_ie)])


def write_series(path, label: str, days: list[Day], series: dict[str, list[float]]) -> None:
    """Date plus one column per named series, e.g. "IE Concentration", "IE Wet", "IE Dry"."""
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Date"] + [f"{label} {name}" for name in series])
        for i, d in enumerate(days):
            w.writerow([d.date] + [round(values[i], 1) for values in series.values()])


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
_STORM_DISPLAY = "%d/%m/%Y, %H:%M:%S"


class LogFormatError(ValueError):
    pass


def read_overflow_events(path, strict: bool = False) -> list[tuple[datetime, datetime]]:
    """Start/Stop rows -> [(start, stop)] as UTC-aware datetimes.

    Lenient (default, for reporting): rows that don't fit are skipped.
    Strict (for rewriting the log): anything unexpected raises LogFormatError, so a rewrite
    can never silently drop rows it did not understand."""
    events: list[tuple[datetime, datetime]] = []
    try:
        f = open(path, newline="")
    except FileNotFoundError:
        if strict:
            raise LogFormatError(f"{path} not found")
        return events

    def bad(line: int, why: str):
        if strict:
            raise LogFormatError(f"{path}, line {line}: {why}")

    pending = None
    with f:
        for n, row in enumerate(csv.reader(f), 1):
            if not any(cell.strip() for cell in row):
                continue                                  # blank line
            if len(row) < 5 or row[3] not in ("Start", "Stop"):
                bad(n, f"unexpected row {row!r}")
                continue
            try:
                when = datetime.strptime(row[4], _STORM_TIME).replace(tzinfo=UTC)
            except ValueError:
                bad(n, f"bad timestamp {row[4]!r}")
                continue
            if row[3] == "Start":
                if pending is not None:
                    bad(n, "Start with no Stop before it")
                pending = when
            elif pending is None:
                bad(n, "Stop with no Start before it")
            else:
                events.append((pending, when))
                pending = None
        if pending is not None:
            bad(n, "log ends with a Start and no Stop")
    return events


def write_overflow_events(path, events: list[tuple[datetime, datetime]]) -> None:
    """Atomic rewrite in the existing six-column layout (csv's default CRLF line endings,
    as the previous script produced)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for start, stop in events:
        for kind, when in (("Start", start), ("Stop", stop)):
            writer.writerow([cfg.STORM_SITE_ID, cfg.STORM_SITE_NAME, cfg.STORM_RECEIVING_WATER, kind,
                             when.astimezone(UTC).strftime(_STORM_TIME),
                             when.astimezone(UTC).strftime(_STORM_DISPLAY)])
    atomic_write(path, buffer.getvalue())
