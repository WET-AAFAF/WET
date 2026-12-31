"""Build the calibration matrices (eC_dF.csv, IE_dF.csv) for one year of lab measurements,
from the original data sources, using the same code the live model uses.

    python proxybuild.py --year 2025 --measurements lab_results.csv
    python proxybuild.py --year 2025 --measurements lab_results.csv --compare-legacy old_files_folder
    python proxybuild.py --year 2025 --measurements lab_results.csv --refresh     # ignore the cache
    python proxybuild.py --year 2025 --measurements lab_results.csv --plan        # show the requests, make none

Needs VISUALCROSSING_KEY in the environment (see config.py). The first run for a year makes
a few dozen requests; every monthly response is cached in <calibration>/cache so a re-run,
or a re-run after a failure, only fetches what is missing.

WHAT IS IN THE FILES
One row per lab measurement. Y is the lab count. For each of Drains, Urban, Storm, Rural
and Recreation there are five columns, T0 .. T4:

    T0 = the contribution of that proxy on the measurement day itself,
    T1 = ... of the proxy one day earlier,  ... T4 = four days earlier   (same as the old files)

and each value is "die-off accumulated": the proxy at that lag, plus everything carried
over from earlier days after the daily bacterial die-off. The columns come from
model.lag_columns - the very function the live model uses to evaluate its equations - so an
equation fitted to these files is evaluated in production on exactly the same quantities.
The columns are indicator-specific (E. coli and Enterococcus die off at different rates),
including Rural. The equations in config.py use the same T0..T4 labels as the columns.

Lab results file: one row per sample - date (16/04/2025, 16-Apr-25 or 2025-04-16), E. coli
count, Enterococcus count. A header row is fine, whatever it is called. A blank count means "not measured"; a 0 is a real count.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import json
import logging
import statistics
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import config as cfg
import model
import sources
import storage
from config import Indicator
from model import Day, accumulate, lag_columns, variable_attr   # noqa: F401  (one shared implementation)

log = logging.getLogger("bathing.proxybuild")


class BuildError(Exception):
    pass


# --------------------------------------------------------------------------
# Lab results
# --------------------------------------------------------------------------
_DATE_FORMATS = ("%d-%b-%y", "%d-%b-%Y", "%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y")


def _parse_date(text: str) -> date | None:
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _number(row: list[str], index: int, line: int) -> float | None:
    if index >= len(row) or not row[index].strip():
        return None
    try:
        return float(row[index])
    except ValueError:
        log.warning("line %d: %r is not a number - treated as not measured", line, row[index])
        return None


def read_lab_results(path) -> dict[date, dict[str, float | None]]:
    """{date: {"ecoli": count | None, "ie": count | None}}. Unlike the model's measurement
    reader, zeros are KEPT here: a lab count of 0 is a genuine observation."""
    results: dict[date, dict[str, float | None]] = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for line, row in enumerate(csv.reader(f), 1):
            if not any(cell.strip() for cell in row):
                continue
            day = _parse_date(row[0])
            if day is None:
                if line > 1:   # the first line is allowed to be a header
                    log.warning("line %d: unreadable date %r - row skipped", line, row[0])
                continue
            if day in results:
                log.warning("line %d: %s appears more than once - the last row is used", line, day)
            results[day] = {"ecoli": _number(row, 1, line), "ie": _number(row, 2, line)}
    return results


# --------------------------------------------------------------------------
# Fetching: by calendar month, cached
# --------------------------------------------------------------------------
def _months(start: date, end: date):
    """Whole calendar months overlapping [start, end] as (first_day, last_day)."""
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def _encode(obj):
    if isinstance(obj, dict):
        return {(k.isoformat() if isinstance(k, date) else k): _encode(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_encode(v) for v in obj]
    return obj


def _decode(obj):
    if isinstance(obj, dict):
        out = {}
        for key, value in obj.items():
            try:
                key = date.fromisoformat(key) if len(key) == 10 else key
            except ValueError:
                pass
            out[key] = _decode(value)
        return out
    if isinstance(obj, list):
        return [_decode(v) for v in obj]
    return obj


class Cache:
    """One JSON file per (source, month). Only months that are safely in the past are stored,
    so a half-finished month is never frozen."""

    def __init__(self, directory, refresh: bool = False):
        self.directory = Path(directory)
        self.refresh = refresh

    def path(self, name: str, first: date) -> Path:
        return self.directory / f"{name}_{first.isoformat()}.json"

    def get(self, name: str, first: date, last: date, fetch, final: bool):
        path = self.path(name, first)
        if path.exists() and not self.refresh:
            return _decode(json.loads(path.read_text(encoding="utf-8")))
        value = fetch(first, min(last, date.today()))
        if final:
            storage.atomic_write(path, json.dumps(_encode(value)))
        return value


def fetch_monthly(cache: Cache, name: str, fetch, start: date, end: date, pair: bool = False):
    """Fetch [start, end] month by month; returns one merged dict (or a pair of dicts)."""
    merged = ({}, {}) if pair else {}
    for first, last in _months(start, end):
        final = last < date.today() - timedelta(days=7)
        try:
            part = cache.get(name, first, last, fetch, final)
        except sources.SourceError as exc:
            raise BuildError(f"{name} failed for {first:%B %Y}: {exc}  (months already fetched "
                             f"are cached; fix the problem and run again)") from exc
        if pair:
            merged[0].update(part[0])
            merged[1].update(part[1])
        else:
            merged.update(part)
        log.info("  %-10s %s", name, first.strftime("%Y-%m"))
    return merged


# --------------------------------------------------------------------------
# Building the daily timeline
# --------------------------------------------------------------------------
@dataclass
class Built:
    days: list[Day]
    coverage: dict[str, tuple[int, int]] = field(default_factory=dict)   # source -> (days with data, days)
    notes: list[str] = field(default_factory=list)


def storm_log_notes(events, first_day: date, last_day: date, first_measurement: date) -> list[str]:
    if not events:
        return ["The spill log has no events at all: the Storm proxy will be zero everywhere."]
    earliest = min(e[0] for e in events).date()
    notes = []
    if not any(e[1].date() >= first_day and e[0].date() <= last_day for e in events):
        notes.append(f"The spill log has no spill between {first_day} and {last_day}: the Storm "
                     f"proxy will be zero throughout.")
    if earliest > first_measurement:
        notes.append(f"The spill log's first event is on {earliest}, after the first measurement "
                     f"({first_measurement}): any earlier spills cannot be in the Storm proxy.")
    return notes


def source_ranges(first_day: date, last_day: date) -> list[tuple[str, date, date]]:
    """(cache name, first date, last date) of everything collect() fetches."""
    return [(f"rain15_trigger{cfg.PEAK_15MIN_TRIGGER_MM}", first_day, last_day),
            ("rain_daily", first_day - timedelta(31), last_day),     # 31 days back for the dry-day count
            ("water_temp", first_day, last_day),
            ("rothay_flow", first_day, last_day),
            ("weather", first_day - timedelta(1), last_day)]


def plan_lines(first_day: date, last_day: date, cache: Cache) -> list[str]:
    lines, total = [], 0
    for name, a, b in source_ranges(first_day, last_day):
        months = list(_months(a, b))
        todo = [m for m in months if cache.refresh or not cache.path(name, m[0]).exists()]
        total += len(todo)
        lines.append(f"  {name:24s} {len(months)} months ({months[0][0]:%b %Y} - {months[-1][0]:%b %Y}), "
                     f"{len(todo)} to fetch")
    lines.append(f"  {total} monthly requests in all"
                 + ("" if cfg.VISUALCROSSING_KEY else "  (VISUALCROSSING_KEY is NOT set)"))
    return lines


def collect(first_day: date, last_day: date, cache: Cache, events) -> Built:
    """Fetch everything for [first_day, last_day] and compute every daily proxy with the
    production code (model.fill_observed_day / model.compute_proxies)."""
    log.info("fetching %s .. %s", first_day, last_day)
    trigger = cfg.PEAK_15MIN_TRIGGER_MM
    rain_total, rain_peak = fetch_monthly(
        cache, f"rain15_trigger{trigger}", lambda a, b: sources.fetch_rain_15min(a, b, trigger),
        first_day, last_day, pair=True)
    gauge = fetch_monthly(cache, "rain_daily", lambda a, b: sources.fetch_rain_daily(a, b),
                          first_day - timedelta(31), last_day)    # 31 days back for the dry-day count
    temps = fetch_monthly(cache, "water_temp", lambda a, b: sources.fetch_water_temp(a, b), first_day, last_day)
    flows = fetch_monthly(cache, "rothay_flow", lambda a, b: sources.fetch_rothay_flow(a, b), first_day, last_day)
    weather = fetch_monthly(cache, "weather", lambda a, b: sources.fetch_weather_days(a, b),
                            first_day - timedelta(1), last_day)

    days = [Day(first_day + timedelta(i)) for i in range((last_day - first_day).days + 1)]
    carry = {"temp": 10.0, "flow": float(cfg.ASSUMED_FLOW)}
    for d in days:
        model.fill_observed_day(d, weather, rain_total, rain_peak, temps, flows, events, carry)
    model.compute_proxies(days, 0, model.merge_daily_rain(gauge, rain_total))

    built = Built(days)
    n = len(days)
    for label, data in (("rain, 15-minute", rain_total), ("rain, daily gauge", gauge),
                        ("water temperature", temps), ("Rothay flow", flows), ("weather", weather)):
        present = sum(1 for d in days if d.date in data)
        built.coverage[label] = (present, n)
        if present < 0.9 * n:
            built.notes.append(f"{label}: only {present} of {n} days have data; the model's "
                               f"fallbacks (last known value / monthly average) fill the rest.")
    return built


# --------------------------------------------------------------------------
# The matrices
# --------------------------------------------------------------------------
def matrix_rows(days: list[Day], ind: Indicator, lab: dict, year: int) -> list[dict]:
    index = {d.date: i for i, d in enumerate(days)}
    columns = lag_columns(days, ind)
    rows = []
    for day in sorted(lab):
        count = lab[day][ind.key]
        if day.year != year or count is None:
            continue
        rows.append({"Date": day.isoformat(), "Y": count, **{c: v[index[day]] for c, v in columns.items()}})
    return rows


def write_matrix(path, rows: list[dict], with_date: bool = True) -> None:
    header = (["Date"] if with_date else []) + ["Y"] + [
        f"{v}_T{lag}" for v in cfg.CALIBRATION_VARIABLES for lag in range(cfg.CALIBRATION_LAGS)]
    lines = [",".join(header)]
    for row in rows:
        cells = [row["Date"]] if with_date else []
        y = row["Y"]
        cells.append(str(int(y)) if float(y).is_integer() else repr(y))
        cells += [f"{row[c]:.9g}" for c in header[len(cells):]]
        lines.append(",".join(cells))
    storage.atomic_write(path, "\n".join(lines) + "\n")


def write_daily_inputs(path, days: list[Day]) -> None:
    """The model's daily inputs and proxies, for inspection and plotting."""
    names = ["date", "rain", "peak", "solar", "wind", "temp", "flow", "spill", "dry_days", "visitor",
             "drains", "urban", "storm", "rural_ec", "rural_ie", "inact_ec", "inact_ie"]
    lines = [",".join(names)]
    for d in days:
        lines.append(",".join(d.date.isoformat() if n == "date" else f"{getattr(d, n):.6g}" for n in names))
    storage.atomic_write(path, "\n".join(lines) + "\n")


# --------------------------------------------------------------------------
# Comparing with the old, hand-built files
# --------------------------------------------------------------------------
def _read_numeric(path) -> dict[str, list[float]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return {name: [float(r[name]) for r in rows] for name in rows[0] if name != "Date"} if rows else {}


def _pearson(a: list[float], b: list[float]) -> float | None:
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va == 0 or vb == 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (va * vb) ** 0.5


def compare_with_legacy(built_path, legacy_path, other_path=None) -> list[str]:
    """Column-by-column agreement of a rebuilt file with an old one (rows are matched by
    position - the old files have no dates - so this only makes sense if the same samples
    are in the same order; the Y check below says whether they are)."""
    new, old = _read_numeric(built_path), _read_numeric(legacy_path)
    lines = [f"--- {Path(built_path).name} compared with {Path(legacy_path).name} ---"]
    n_new, n_old = len(new["Y"]), len(old["Y"])
    if n_new != n_old:
        return lines + [f"  different row counts (rebuilt {n_new}, old {n_old}): cannot compare by position"]
    same_y = sum(a == b for a, b in zip(new["Y"], old["Y"]))
    note = ""
    if same_y <= 0.9 * n_new:
        note = "  <-- rows are probably not the same samples in the same order"
        if other_path and Path(other_path).exists():           # is the old Y really the OTHER indicator's counts?
            other_y = _read_numeric(other_path).get("Y", [])
            copied = sum(a == b for a, b in zip(old["Y"], other_y)) if len(other_y) == n_old else 0
            if copied > 0.9 * n_old:
                note = (f"  <-- the old file's Y equals the OTHER indicator's counts in {copied} of {n_old} rows: "
                        f"it looks copied from the other indicator, so fits made from it targeted the wrong counts")
    lines.append(f"  Y identical in {same_y} of {n_new} rows{note}")
    for variable in cfg.CALIBRATION_VARIABLES:
        same, reverse, ratios = [], [], []
        for lag in range(cfg.CALIBRATION_LAGS):
            a = new[f"{variable}_T{lag}"]
            b = old[f"{variable}_T{lag}"]
            b_rev = old[f"{variable}_T{cfg.CALIBRATION_LAGS - 1 - lag}"]
            r, r_rev = _pearson(a, b), _pearson(a, b_rev)
            if r is not None:
                same.append(r)
            if r_rev is not None:
                reverse.append(r_rev)
            positive = [x / y for x, y in zip(a, b) if x > 0 and y > 0]
            if positive:
                ratios.append(statistics.median(positive))
        mean = lambda xs: f"{sum(xs) / len(xs):6.3f}" if xs else "   n/a"   # noqa: E731
        scale = f"{statistics.median(ratios):.3g}" if ratios else "n/a"
        lines.append(f"  {variable:11s} mean r by lag: {mean(same)}   (lags reversed: {mean(reverse)})"
                     f"   median new/old: {scale}")
    lines.append("  r near 1 = same shape; 'median new/old' far from 1 = different scale/units "
                 "(weights fitted on the old units will not transfer).")
    return lines


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------
def build_year(year: int, lab_path, out_dir, cache_dir, storm_log, refresh: bool = False,
               with_date: bool = True, plan_only: bool = False) -> list[str]:
    lab = {d: v for d, v in read_lab_results(lab_path).items() if d.year == year}
    if not lab:
        raise BuildError(f"{lab_path} has no results dated {year}")
    first_measurement, last_measurement = min(lab), max(lab)
    first_day = first_measurement - timedelta(days=cfg.CALIBRATION_WARMUP_DAYS)
    events = storage.read_overflow_events(storm_log)
    cache = Cache(cache_dir, refresh)

    if plan_only:
        return [f"Plan for {year}: {len(lab)} samples, data span {first_day} .. {last_measurement}"] \
            + plan_lines(first_day, last_measurement, cache)
    name, a, b = source_ranges(first_day, last_measurement)[-1]       # the weather (Visual Crossing) requests
    if not cfg.VISUALCROSSING_KEY and any(cache.refresh or not cache.path(name, m[0]).exists() for m in _months(a, b)):
        raise BuildError("VISUALCROSSING_KEY is not set (needed for the weather months not already cached); "
                         "nothing has been fetched yet")

    built = collect(first_day, last_measurement, cache, events)
    built.notes[:0] = storm_log_notes(events, first_day, last_measurement, first_measurement)

    out_dir = Path(out_dir)
    report = [f"Calibration data for {year}",
              f"Lab results: {len(lab)} dates between {first_measurement} and {last_measurement}",
              f"Data span: {first_day} .. {last_measurement} ({cfg.CALIBRATION_WARMUP_DAYS} warm-up days)",
              "Source coverage (days with data / days in span):"]
    report += [f"  {label:20s} {have:4d} / {total}" for label, (have, total) in built.coverage.items()]
    files = {"ecoli": "eC_dF.csv", "ie": "IE_dF.csv"}
    for ind in cfg.INDICATORS:
        rows = matrix_rows(built.days, ind, lab, year)
        write_matrix(out_dir / files[ind.key], rows, with_date)
        report.append(f"{files[ind.key]}: {len(rows)} rows")
    write_daily_inputs(out_dir / f"daily_inputs_{year}.csv", built.days)
    report.append(f"daily_inputs_{year}.csv: {len(built.days)} days of inputs and proxies")
    report += ["Notes:"] + [f"  ! {n}" for n in built.notes] if built.notes else ["No data warnings."]
    storage.atomic_write(out_dir / "build_report.txt", "\n".join(report) + "\n")
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--year", type=int, required=True, help="year of the lab measurements, e.g. 2025")
    parser.add_argument("--measurements", default=str(cfg.MEASUREMENTS_CSV),
                        help="lab results file: date, E. coli, Enterococcus (default: measurements.csv)")
    parser.add_argument("--storm-log", default=str(cfg.STORM_CSV), help="spill log (default: ambleside_storm.csv)")
    parser.add_argument("--out", default=None, help="output folder (default: <calibration>/<year>)")
    parser.add_argument("--cache", default=None, help="cache folder (default: <calibration>/cache)")
    parser.add_argument("--refresh", action="store_true", help="ignore cached responses and fetch again")
    parser.add_argument("--plan", action="store_true", help="show the requests that would be made, then stop")
    parser.add_argument("--no-date", action="store_true", help="omit the Date column (the exact old layout)")
    parser.add_argument("--compare-legacy", metavar="FOLDER",
                        help="folder holding the old eC_dF.csv and IE_dF.csv, to compare the rebuilt files with")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    out = Path(args.out or cfg.CALIBRATION_DIR / str(args.year))
    try:
        report = build_year(args.year, args.measurements, out, args.cache or cfg.CALIBRATION_DIR / "cache",
                            args.storm_log, args.refresh, with_date=not args.no_date, plan_only=args.plan)
        print("\n".join(report))
        if args.compare_legacy and not args.plan:
            for name in ("eC_dF.csv", "IE_dF.csv"):
                legacy = Path(args.compare_legacy) / name
                other = out / ("IE_dF.csv" if name == "eC_dF.csv" else "eC_dF.csv")
                print("\n".join([""] + (compare_with_legacy(out / name, legacy, other) if legacy.exists()
                                        else [f"{legacy} not found - comparison skipped"])))
    except (BuildError, sources.SourceError, OSError) as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
