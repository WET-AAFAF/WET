"""The bacteria model. Pure functions and one dataclass: no network, no files.

One `Day` per calendar day. Observed and forecast days go through the same code; only
the way their inputs are filled in differs (see main.py).
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

import config as cfg
from config import Indicator

UTC = timezone.utc
RANK = ["EXCELLENT", "GOOD", "SUFFICIENT", "POOR"]


@dataclass
class Day:
    date: date
    forecast: bool = False
    # inputs
    rain: float = 0.0                # total rain, mm
    peak: float = 0.0                # rain above the peak trigger, mm
    solar: float | None = None       # kWh/m2
    wind: float = cfg.DEFAULT_WIND   # degrees
    temp: float = 10.0               # water temperature, C
    flow: float = cfg.ASSUMED_FLOW   # m3/s
    spill: float = 0.0               # fraction of the day the overflow was (or is expected to be) spilling
    # proxies
    dry_days: int = 0
    visitor: float = 0.0
    drains: float = 0.0
    urban: float = 0.0
    storm: float = 0.0
    rural_ec: float = 0.0
    rural_ie: float = 0.0
    inact_ec: float = 0.0            # fraction of E. coli surviving the day
    inact_ie: float = 0.0


@dataclass
class StatusRow:
    ec95: float
    ec90: float
    ec: str
    ie95: float
    ie90: float
    ie: str
    overall: str
    storm: str


# --------------------------------------------------------------------------
# Filling a Day's inputs from fetched data (shared by main.py and proxybuild.py, so the
# production run and the calibration always treat the data identically)
# --------------------------------------------------------------------------
def merge_daily_rain(gauge_daily: dict[date, float], rain_total: dict[date, float]) -> dict[date, float]:
    """Daily rain for dry-day counting: the daily gauge, with its missing days filled from the
    15-minute totals."""
    merged = dict(gauge_daily)
    for day, mm in rain_total.items():
        merged.setdefault(day, mm)
    return merged


def fill_observed_day(d: "Day", weather: dict, rain_total: dict, rain_peak: dict, temps: dict,
                      flows: dict, events: list, carry: dict) -> None:
    """Inputs for one observed day. `carry` ({"temp", "flow"}) holds the last known water
    temperature and flow between calls, used when a day has no reading."""
    w = weather.get(d.date, {})
    d.solar = w.get("solar", cfg.SOLAR_MONTHLY[d.date.month - 1])
    d.wind = w.get("wind", cfg.DEFAULT_WIND)
    d.rain = rain_total.get(d.date, 0.0)
    d.peak = rain_peak.get(d.date, 0.0)
    carry["temp"] = d.temp = temps.get(d.date, carry["temp"])
    carry["flow"] = d.flow = flows.get(d.date, carry["flow"])
    d.spill = spill_fraction(events, d.date)


# --------------------------------------------------------------------------
# Visitors
# --------------------------------------------------------------------------
def is_school_holiday(day: date) -> bool:
    return any(start <= day <= end for start, end, _ in cfg.SCHOOL_HOLIDAYS)


def visitor_fraction(day: date, two_day_sunshine: float) -> float:
    const, slope = cfg.VISITOR_COEFFS[(day.weekday() >= 5, is_school_holiday(day))]
    return (two_day_sunshine * slope + const) / cfg.VISITOR_MAX


# --------------------------------------------------------------------------
# Inactivation
# --------------------------------------------------------------------------
def inactivation(solar: float, temp: float, ind: Indicator) -> float:
    """Fraction of bacteria surviving a day, from sunshine and water temperature."""
    dull_limit = cfg.K20_SUNNY_DAY * cfg.K20_SLOPE
    if solar <= dull_limit:
        sun = 0.0
    elif solar > cfg.K20_SUNNY_DAY:
        sun = 1.0
    else:
        sun = (solar - dull_limit) / (cfg.K20_SUNNY_DAY * (1 - cfg.K20_SLOPE))
    k20 = ind.k20_dull + (ind.k20_sunny - ind.k20_dull) * sun
    return math.exp(-1 * ind.q10 ** ((temp - 20) / 10) * k20)


# --------------------------------------------------------------------------
# Dry days (manure build-up)
# --------------------------------------------------------------------------
def _dry_run_before(rain: dict[date, float], day: date) -> int:
    """If `day` is wet, the number of consecutive dry days (max 29) before it, else 0."""
    if rain.get(day, 0.0) <= cfg.MANURE_DRY_DAY_MM:
        return 0
    count = 0
    for back in range(1, 30):
        if rain.get(day - timedelta(back), 0.0) <= cfg.MANURE_DRY_DAY_MM:
            count += 1
        else:
            break
    return count


def dry_day_index(rain: dict[date, float], day: date) -> int:
    """Matches Getvalues.py: judged on the previous day's rain, taking the larger of the
    last two days' values. (Predictbacteria.py used the same day's rain, one day later -
    check with a before/after diff that this is the convention you want.)"""
    return max(_dry_run_before(rain, day - timedelta(1)),
               _dry_run_before(rain, day - timedelta(2)))


# --------------------------------------------------------------------------
# Storm overflow
# --------------------------------------------------------------------------
def spill_fraction(events: list[tuple[datetime, datetime]], day: date) -> float:
    start = datetime.combine(day, time.min, tzinfo=UTC)
    end = start + timedelta(days=1)
    seconds = sum(max(0.0, (min(e, end) - max(s, start)).total_seconds()) for s, e in events)
    return min(1.0, seconds / 86400)


def _wind_carries(wind: float) -> bool:
    return cfg.WIND_FROM <= wind <= cfg.WIND_TO


def _apply_storm(days: list[Day], first: int) -> None:
    """Convert spill fractions to cfu, carrying a day's spill into the next if the wind is right."""
    carry = 0.0
    for i in range(first, len(days)):
        d = days[i]
        converted = cfg.STORM_CFU / d.flow * d.spill
        following = days[i + 1] if i + 1 < len(days) else None
        new_carry = converted if following and _wind_carries(following.wind) else 0.0
        d.storm = converted + carry if _wind_carries(d.wind) else carry
        carry = new_carry


def compute_proxies(days: list[Day], first: int, daily_rain: dict[date, float]) -> None:
    """Fill in every proxy for days[first:]. Earlier days are left as loaded from file."""
    for i in range(first, len(days)):
        d = days[i]
        assert d.solar is not None, f"no solar value for {d.date}"
        previous = days[i - 1].solar if i > 0 else None
        d.visitor = visitor_fraction(d.date, d.solar + (d.solar if previous is None else previous))
        d.dry_days = dry_day_index(daily_rain, d.date)
        d.drains = d.peak * d.visitor
        d.urban = d.rain * d.visitor
        d.rural_ec = d.rain * cfg.ECOLI.manure[d.dry_days]
        d.rural_ie = d.rain * cfg.IE.manure[d.dry_days]
        d.inact_ec = inactivation(d.solar, d.temp, cfg.ECOLI)
        d.inact_ie = inactivation(d.solar, d.temp, cfg.IE)
    _apply_storm(days, first)


# --------------------------------------------------------------------------
# Concentrations: the fitted equations
# --------------------------------------------------------------------------
def variable_attr(variable: str, ind: Indicator) -> str:
    """The Day attribute behind an equation variable ("Rural" depends on the indicator)."""
    return ind.rural_attr if variable == "Rural" else cfg.CALIBRATION_ATTR[variable]


def accumulate(series: list[float], survival: list[float], lag: int) -> list[float]:
    """S[d] = S[d-1] * survival[d] + series[d - lag]: a proxy `lag` days earlier, plus everything
    carried over from before after the daily die-off. (Days before the start contribute 0.)"""
    out, previous = [], 0.0
    for i, s in enumerate(survival):
        previous = previous * s + (series[i - lag] if i >= lag else 0.0)
        out.append(previous)
    return out


def lag_columns(days: list[Day], ind: Indicator) -> dict[str, list[float]]:
    """{"Drains_T0": [...], ..., "Recreation_T4": [...]}: every variable at every lag, die-off
    accumulated with this indicator's survival. These are the columns of the calibration files
    (proxybuild.py uses this same function), so what was fitted is what is evaluated."""
    survival = [getattr(d, ind.inact_attr) for d in days]
    columns = {}
    for variable in cfg.CALIBRATION_VARIABLES:
        series = [getattr(d, variable_attr(variable, ind)) for d in days]
        for lag in range(cfg.CALIBRATION_LAGS):
            columns[f"{variable}_T{lag}"] = accumulate(series, survival, lag)
    return columns


def equation_value(columns: dict[str, list[float]], i: int, eq) -> float:
    return eq.intercept + sum(
        term.coef * sum(w * columns[f"{var}_T{lag}"][i] for var, lags in term.parts.items()
                        for lag, w in lags.items())
        for term in eq.terms)


def concentration_series(days: list[Day], ind: Indicator) -> tuple[list[float], dict[str, list[float]]]:
    """(concentration per day, {equation name: its value per day}). The concentration is the
    largest of the indicator's equations (a single equation is just itself)."""
    columns = lag_columns(days, ind)
    parts = {eq.name: [equation_value(columns, i, eq) for i in range(len(days))] for eq in ind.equations}
    return [max(values) for values in zip(*parts.values())], parts


# --------------------------------------------------------------------------
# Rolling statistics and classification
# --------------------------------------------------------------------------
def percentiles(values: list[float]) -> tuple[float, float]:
    """(95th, 90th) percentile assuming a log-normal distribution."""
    logs = [math.log10(v) for v in values]
    mean, sd = statistics.mean(logs), statistics.stdev(logs)
    return 10 ** (mean + sd * cfg.Z_95TH), 10 ** (mean + sd * cfg.Z_90TH)


def classify(p95: float, p90: float, bands: cfg.Bands) -> str:
    if p95 < bands.excellent:
        return "EXCELLENT"
    if p95 < bands.good:
        return "GOOD"
    if p90 < bands.sufficient:
        return "SUFFICIENT"
    return "POOR"


def build_status(days: list[Day], reported: dict[str, list[float]]) -> list[StatusRow | None]:
    """One row per day (None for the first SUMMARY_DAYS). Each row summarises the
    SUMMARY_DAYS days *before* that day, as the original did."""
    n = cfg.SUMMARY_DAYS
    bands = cfg.BANDS[cfg.BATHING_WATER_TYPE]
    rows: list[StatusRow | None] = [None] * len(days)
    for i in range(n, len(days)):
        ec95, ec90 = percentiles(reported["ecoli"][i - n:i])
        ie95, ie90 = percentiles(reported["ie"][i - n:i])
        ec = classify(ec95, ec90, bands["ecoli"])
        ie = classify(ie95, ie90, bands["ie"])
        spilling = days[i].spill > 0
        rows[i] = StatusRow(ec95, ec90, ec, ie95, ie90, ie,
                            overall="SPILLING" if spilling else max(ec, ie, key=RANK.index),
                            storm="SPILLING" if spilling else "CLEAR")
    return rows
