"""All tunable constants for the Windermere bacteria model.

Change numbers here, not in the logic. Values are copied unchanged from
Getvalues.py / Predictbacteria.py unless a comment says otherwise.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

# --------------------------------------------------------------------------
# Files
# --------------------------------------------------------------------------
DATA_DIR = Path(os.environ.get("BATHING_DATA_DIR", "."))
PROXIES_CSV = DATA_DIR / "proxies.csv"
PROXIES_ERROR_CSV = DATA_DIR / "proxies_error.csv"
PROXIES_FUTURE_CSV = DATA_DIR / "proxies_future.csv"
MEASUREMENTS_CSV = DATA_DIR / "measurements.csv"
STORM_CSV = DATA_DIR / "ambleside_storm.csv"
STATUS_CSV = DATA_DIR / "status.csv"
STATUS_FUTURE_CSV = DATA_DIR / "status_future.csv"
MESSAGE_TXT = DATA_DIR / "message.txt"

# --------------------------------------------------------------------------
# Run window
# --------------------------------------------------------------------------
REPORTING_START = date(2026, 1, 1)  # model start; cumulative counts warm up from here
REFRESH_DAYS = 30                   # if proxies.csv is newer than this, recompute only this many days
FORECAST_DAYS = 4                   # today + 3
HTTP_TIMEOUT = 30                   # seconds

# --------------------------------------------------------------------------
# Data sources (the Visual Crossing key comes from the environment - never hardcode it)
# --------------------------------------------------------------------------
VISUALCROSSING_KEY = os.environ.get("VISUALCROSSING_KEY", "")
VC_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
VC_LOCATION = "LA22 9EX"

HYDROLOGY_URL = "https://environment.data.gov.uk/hydrology/id/measures"
MEASURE_RAIN_15MIN = "83e1eafc-df1d-4378-a288-16d22bec4945-rainfall-t-900-mm-qualified"
MEASURE_RAIN_DAILY = "83e1eafc-df1d-4378-a288-16d22bec4945-rainfall-t-86400-mm-qualified"
MEASURE_WATER_TEMP = "E08160A-temp-i-subdaily-C"
MEASURE_ROTHAY_LEVEL = "c94e98db-7594-4a48-9c24-d1e8a8d54bbf-level-i-900-m-qualified"

ARCGIS_URL = ("https://services5.arcgis.com/5eoLvR0f8HKb7HWP/arcgis/rest/services/"
              "UU_Storm_Overflow_Status/FeatureServer/0/query")
ARCGIS_OBJECT_ID = 514

# Spill log (ambleside_storm.csv), maintained by stormlog.py
STORM_SITE_ID = "UU-UUP00114"
STORM_SITE_NAME = "Ambleside WWTW"
STORM_RECEIVING_WATER = "River Rothay"
# Spills that overlap, or are separated by less than this, are one event. This also heals
# duplicate records of the same spill (e.g. start times a few seconds apart).
STORM_MERGE_GAP = timedelta(minutes=10)

# --------------------------------------------------------------------------
# Rain, manure and dry days
# --------------------------------------------------------------------------
PEAK_15MIN_TRIGGER_MM = 1.48   # min rain in 15 min to count as "peak"
# TODO calibrate: the forecast uses HOURLY totals against this trigger, which is not
# equivalent to the 15-minute trigger above. Kept equal to preserve old behaviour.
FORECAST_PEAK_TRIGGER_MM = 1.48
MANURE_DRY_DAY_MM = 2          # rain at or below this (mm) is a dry day

MANURE_ECOLI = (
    1.00, 1.00, 1.90, 2.70, 3.43, 4.08, 4.66, 5.18, 5.66, 6.08, 6.46, 6.80, 7.10, 7.38,
    7.62, 7.84, 8.04, 8.22, 8.38, 8.53, 8.65, 8.77, 8.87, 8.97, 9.05, 9.13, 9.20, 9.26,
    9.31, 9.36, 9.40,
)
MANURE_IE = (
    1.00, 1.00, 2.09, 3.28, 4.57, 5.97, 7.51, 9.18, 11.00, 12.98, 15.13, 17.48, 20.04,
    22.83, 25.87, 29.17, 32.78, 36.70, 40.97, 45.62, 50.69, 56.21, 62.23, 68.78, 75.91,
    83.68, 92.15, 101.36, 111.40, 122.34, 134.25,
)
assert len(MANURE_ECOLI) == len(MANURE_IE) == 31

# --------------------------------------------------------------------------
# Sunshine, wind, inactivation
# --------------------------------------------------------------------------
SOLAR_MONTHLY = [2.8, 3.1, 7.4, 17.0, 19.7, 15.5, 16.7, 15.0, 9.4, 4.7, 2.4, 1.9]  # kWh/m2/day
DEFAULT_WIND = 210            # used when no wind data: SW
K20_SLOPE = 0.75
K20_SUNNY_DAY = 20            # solar energy at/above which the sunny rate applies

# --------------------------------------------------------------------------
# Storm overflow
# --------------------------------------------------------------------------
STORM_CFU = 6000000 * 1843 * 0.9 / 3600 / 24   # cfu in storm overflow
ASSUMED_FLOW = 10             # m3/s, used for forecast days
WIND_FROM = 160               # wind direction range that carries overflow to the waterhead
WIND_TO = 220
STORM_OVERFLOW_LIMIT_MM = 60  # rain over two days likely to cause an overflow

# --------------------------------------------------------------------------
# Visitors: (is_weekend, is_school_holiday) -> (constant, slope)
# --------------------------------------------------------------------------
VISITOR_COEFFS = {
    (True, True): (80.637, 0.66896),
    (False, True): (57.978, 0.75152),
    (True, False): (62.715, 1.02456),
    (False, False): (47.053, 0.64024),
}
VISITOR_MAX = 125

# Westmorland and Furness school holidays, weekends included: "start end label".
# Single-day entries repeat the date. To extend, add lines here.
_HOLIDAYS = """
2024-12-20 2025-01-07 Christmas 2024/25
2025-02-15 2025-02-23 February half term 2025
2025-04-05 2025-04-21 Easter 2025
2025-05-05 2025-05-05 Early May bank holiday 2025
2025-05-24 2025-06-01 May half term 2025
2025-07-19 2025-09-02 Summer 2025
2025-10-25 2025-11-02 October half term 2025
2025-12-20 2026-01-06 Christmas 2025/26
2026-02-14 2026-02-22 February half term 2026
2026-03-28 2026-04-12 Easter 2026
2026-05-04 2026-05-04 Early May bank holiday 2026
2026-05-23 2026-05-31 May half term 2026
2026-07-18 2026-09-01 Summer 2026
2026-10-24 2026-11-01 October half term 2026
2026-12-19 2027-01-04 Christmas 2026/27
2027-02-13 2027-02-21 February half term 2027
2027-03-26 2027-04-11 Easter 2027
2027-05-03 2027-05-03 Early May bank holiday 2027
2027-05-29 2027-06-06 May half term 2027
2027-07-17 2027-09-05 Summer 2027
2027-10-23 2027-10-31 October half term 2027
2027-12-18 2028-01-04 Christmas 2027/28
2028-02-12 2028-02-20 February half term 2028
2028-04-01 2028-04-17 Easter 2028
2028-05-01 2028-05-01 Early May bank holiday 2028
2028-05-27 2028-06-04 May half term 2028
2028-07-21 2028-09-05 Summer 2028
2028-10-28 2028-11-05 October half term 2028
2028-12-21 2029-01-03 Christmas 2028/29
2029-02-17 2029-02-25 February half term 2029
2029-03-30 2029-04-16 Easter 2029
2029-05-07 2029-05-07 Early May bank holiday 2029
2029-05-26 2029-06-03 May half term 2029
2029-07-21 2029-09-02 Summer 2029 (end date estimated)
"""


def _parse_holidays(text: str) -> list[tuple[date, date, str]]:
    rows = []
    for line in text.strip().splitlines():
        start, end, label = line.split(maxsplit=2)
        rows.append((date.fromisoformat(start), date.fromisoformat(end), label))
    return rows


SCHOOL_HOLIDAYS = _parse_holidays(_HOLIDAYS)
# Catches typos such as an end date in the wrong year, which silently never matched before.
assert all(s <= e for s, e, _ in SCHOOL_HOLIDAYS), "holiday end date before start date"


# --------------------------------------------------------------------------
# Bacteria indicators
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Term:
    """coef * (weight * variable-at-lag + weight * variable-at-lag + ...)

    `parts` maps a variable name (Drains, Urban, Storm, Rural, Recreation) to {lag: weight}.
    Lag 0 (T0) is the day itself, lag 4 (T4) is four days earlier - exactly the way the columns
    of the calibration files built by proxybuild.py are labelled. "Rural" means this
    indicator's own rural proxy."""
    coef: float
    parts: dict


@dataclass(frozen=True)
class Equation:
    name: str
    intercept: float
    terms: tuple


@dataclass(frozen=True)
class Indicator:
    key: str            # "ecoli" / "ie": key in status
    label: str          # CSV header label
    csv_name: str       # observed output file
    future_csv_name: str
    equations: tuple    # the fitted equations; the reported concentration is the largest of them
    q10: float          # die-off (see model.inactivation)
    k20_dull: float
    k20_sunny: float
    manure: tuple
    rural_attr: str     # which Day attribute holds this indicator's rural proxy
    inact_attr: str     # which Day attribute holds this indicator's daily survival fraction


# Concentrations are read straight from these equations: there is no running total, no
# best-fit slope and no lab-measurement reset any more. Each equation is
#   intercept + sum over terms of  coef * (sum of weight * <die-off-accumulated proxy at lag>)
ECOLI = Indicator(
    key="ecoli", label="Ecoli", csv_name="ecoli.csv", future_csv_name="ecoli_future.csv",
    equations=(
        Equation("full", 5.0583, (
            Term(20.5458, {"Drains": {0: 0.402, 1: 0.372, 2: 0.020, 3: 0.206}}),
            Term(0.1501, {"Storm": {0: 0.280, 1: 0.720}}),
            Term(0.8455, {"Rural": {0: 0.200, 2: 0.775, 3: 0.024}}),
        )),
    ),
    q10=1.783, k20_dull=0.504, k20_sunny=0.728,
    manure=MANURE_ECOLI, rural_attr="rural_ec", inact_attr="inact_ec",
)
IE = Indicator(
    key="ie", label="IE", csv_name="ie.csv", future_csv_name="ie_future.csv",
    equations=(     # the reported value is the larger of the two
        Equation("wet", 6.8922, (
            Term(0.3867, {"Rural": {3: 1.0}}),
        )),
        Equation("dry", 3.4809, (
            Term(11.1892, {"Drains": {1: 0.498, 4: 0.502}}),
            Term(0.1877, {"Rural": {0: 0.730, 1: 0.051, 2: 0.218}}),
        )),
    ),
    q10=1.496, k20_dull=0.374, k20_sunny=0.997,
    manure=MANURE_IE, rural_attr="rural_ie", inact_attr="inact_ie",
)
INDICATORS = (ECOLI, IE)

# --------------------------------------------------------------------------
# Classification
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Bands:
    excellent: float    # 95th percentile below this -> EXCELLENT
    good: float         # 95th percentile below this -> GOOD
    sufficient: float   # 90th percentile below this -> SUFFICIENT, else POOR


# The original code used the COASTAL limits. Windermere is an inland water, whose limits
# are higher - the values below are from memory, so check them against the Bathing Water
# Regulations 2013 before switching.
BANDS = {
    "coastal": {"ecoli": Bands(250, 500, 500), "ie": Bands(100, 200, 185)},
    "inland": {"ecoli": Bands(500, 1000, 900), "ie": Bands(200, 400, 330)},
}
BATHING_WATER_TYPE = "coastal"

SUMMARY_DAYS = 8        # rolling window for the percentile statistics (the old "number_epa_days")
Z_90TH = 1.28155
Z_95TH = 1.64485

# 8-character display text
DISPLAY = {"EXCELLENT": "EXCEL.NT", "SUFFICIENT": "SUFFICNT"}


# --------------------------------------------------------------------------
# Web report (report.py)
# --------------------------------------------------------------------------
REPORT_DIR = Path(os.environ.get("BATHING_REPORT_DIR", str(DATA_DIR / "report")))
SUMMARY_JSON = DATA_DIR / "summary.json"          # written by main.py, read by report.py
CONTENT_JSON = Path(__file__).with_name("content.json")   # all the page wording
# Where the graphs will be served from, e.g. https://aafaf.uk/wp-content/uploads/2026/12/
# Empty = relative file names (fine when the page and images are uploaded together).
IMAGE_BASE_URL = os.environ.get("BATHING_IMAGE_BASE_URL", "")
TABLE_DAYS = 30           # rows in the history table
RECENT_SUMMARY_DAYS = 7   # days in the recent-summary box (yesterday first)
GRAPH_DAYS = 365          # days shown in the graphs (the latest N, if more exist)
STALE_AFTER_DAYS = 2      # newest modelled day older than this -> page shows UNAVAILABLE
STALE_AFTER_HOURS = 36    # summary.json older than this -> page shows UNAVAILABLE
LOG_SCALE = True          # graphs: log y-axis instead of clipping large values


# --------------------------------------------------------------------------
# Calibration (proxybuild.py builds the data, correlate.py fits the weights)
# --------------------------------------------------------------------------
CALIBRATION_DIR = DATA_DIR / "calibration"
CALIBRATION_WARMUP_DAYS = 45   # data wanted before the first measurement: dry-day history (31 days) plus die-off tail
CALIBRATION_VARIABLES = ("Drains", "Urban", "Storm", "Rural", "Recreation")   # column prefixes, in order
CALIBRATION_LAGS = 5           # T0 (measurement day) .. T4 (four days earlier)
# Day attribute behind each variable; "Rural" depends on the indicator (Indicator.rural_attr)
CALIBRATION_ATTR = {"Drains": "drains", "Urban": "urban", "Storm": "storm", "Recreation": "visitor"}


# Catch typos in an equation at import time rather than in a day's results.
for _ind in INDICATORS:
    for _eq in _ind.equations:
        for _term in _eq.terms:
            for _var, _lags in _term.parts.items():
                assert _var in CALIBRATION_VARIABLES, f"{_ind.key}/{_eq.name}: unknown variable {_var!r}"
                assert all(0 <= _lag < CALIBRATION_LAGS for _lag in _lags), f"{_ind.key}/{_eq.name}: bad lag for {_var}"
