"""Everything that talks to the outside world. Each fetch returns plain dicts keyed by date
and raises SourceError on any failure, so the caller decides what a failure means."""
from __future__ import annotations

import csv
import logging
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

import requests

import config as cfg

log = logging.getLogger(__name__)
UTC = timezone.utc


class SourceError(Exception):
    pass


def get_json(url: str, **params):
    try:
        r = requests.get(url, params=params or None, timeout=cfg.HTTP_TIMEOUT)
        r.raise_for_status()
        return r.json()
    except (requests.RequestException, ValueError) as exc:  # ValueError covers bad JSON
        raise SourceError(f"{url}: {exc}") from exc


# --------------------------------------------------------------------------
# Environment Agency hydrology
# --------------------------------------------------------------------------
def _hydrology(measure: str, start: date, end: date) -> list[dict]:
    data = get_json(f"{cfg.HYDROLOGY_URL}/{measure}/readings.json",
                    **{"min-date": start.isoformat(), "max-date": end.isoformat()})
    try:
        return data["items"]
    except (KeyError, TypeError) as exc:
        raise SourceError(f"unexpected hydrology response for {measure}") from exc


def _by_day(items: list[dict]) -> dict[date, list[float]]:
    out: dict[date, list[float]] = defaultdict(list)
    for item in items:
        if item.get("value") is not None:
            out[date.fromisoformat(item["date"])].append(item["value"])
    return out


def fetch_rain_15min(start: date, end: date, trigger: float):
    """Brathay 15-minute rain -> ({day: total mm}, {day: mm above the peak trigger})."""
    total: dict[date, float] = defaultdict(float)
    peak: dict[date, float] = defaultdict(float)
    for item in _hydrology(cfg.MEASURE_RAIN_15MIN, start, end):
        mm = item.get("value") or 0.0   # a missing value means no rain
        day = date.fromisoformat(item["date"])
        total[day] += mm
        if mm > trigger:
            peak[day] += mm - trigger
    return dict(total), dict(peak)


def fetch_rain_daily(start: date, end: date) -> dict[date, float]:
    return {d: sum(v) for d, v in _by_day(_hydrology(cfg.MEASURE_RAIN_DAILY, start, end)).items()}


def fetch_water_temp(start: date, end: date) -> dict[date, float]:
    """Windermere temperature, taken from the Leven: daily mean."""
    return {d: sum(v) / len(v)
            for d, v in _by_day(_hydrology(cfg.MEASURE_WATER_TEMP, start, end)).items()}


def _flow_from_level(level: float) -> float:
    return 2.0322 * (100.24 * level ** 2 - 8.0091 * level + 0.2402) + 0.51


def fetch_rothay_flow(start: date, end: date) -> dict[date, float]:
    """Brathay/Rothay flow in m3/s from the Rothay level (data runs about 3 days behind)."""
    return {d: _flow_from_level(sum(v) / len(v))
            for d, v in _by_day(_hydrology(cfg.MEASURE_ROTHAY_LEVEL, start, end)).items()}


# --------------------------------------------------------------------------
# Visual Crossing (observed + forecast weather)
# --------------------------------------------------------------------------
def _num(value, default):
    return default if value is None else value


def _visualcrossing(start: date, end: date, elements: str, include: str) -> list[dict]:
    if not cfg.VISUALCROSSING_KEY:
        raise SourceError("VISUALCROSSING_KEY environment variable is not set")
    url = f"{cfg.VC_URL}/{quote(cfg.VC_LOCATION)}/{start.isoformat()}/{end.isoformat()}"
    data = get_json(url, unitGroup="uk", key=cfg.VISUALCROSSING_KEY, contentType="json",
                    elements=elements, include=include)
    try:
        return data["days"]
    except (KeyError, TypeError) as exc:
        raise SourceError("unexpected Visual Crossing response") from exc


def fetch_weather_days(start: date, end: date) -> dict[date, dict]:
    """{day: {"solar": kWh/m2, "wind": degrees, "precip": mm}}; nulls get safe defaults."""
    out = {}
    for item in _visualcrossing(start, end, "datetime,precip,solarenergy,winddir", "days"):
        day = date.fromisoformat(item["datetime"])
        out[day] = {
            "solar": _num(item.get("solarenergy"), cfg.SOLAR_MONTHLY[day.month - 1]),
            "wind": _num(item.get("winddir"), cfg.DEFAULT_WIND),
            "precip": _num(item.get("precip"), 0.0),
        }
    return out


def fetch_hourly_peak(start: date, end: date, trigger: float) -> dict[date, float]:
    """Forecast hourly rain above the trigger, summed per day."""
    out = {}
    for item in _visualcrossing(start, end, "datetime,precip", "hours"):
        hours = item.get("hours") or []
        out[date.fromisoformat(item["datetime"])] = sum(
            h["precip"] - trigger for h in hours if (h.get("precip") or 0.0) > trigger)
    return out


# --------------------------------------------------------------------------
# United Utilities storm overflow
# --------------------------------------------------------------------------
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


def fetch_current_spill() -> datetime | None:
    """Start time of the current spill, or None if the overflow is not spilling."""
    data = get_json(cfg.ARCGIS_URL, objectIds=cfg.ARCGIS_OBJECT_ID,
                    outFields="Current_State,StatusStart", returnGeometry="false", f="json")
    try:
        attrs = data["features"][0]["attributes"]
        if attrs["Current_State"] != "Spill":
            return None
        return datetime.fromtimestamp(int(attrs["StatusStart"]) / 1000, tz=UTC)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise SourceError("unexpected storm overflow response") from exc
