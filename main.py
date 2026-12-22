"""Run the bathing-water model.

    python main.py                 observed run + 4-day forecast
    python main.py --no-forecast   observed run only

Observed days (start .. yesterday) and forecast days (today .. today+3) sit on ONE
timeline and go through the same model code, so the forecast starts from the model's
own raw state rather than from re-read, already-adjusted CSV values.
"""
from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, timedelta, timezone

import config as cfg
import model
import sources
import storage
from model import Day

log = logging.getLogger("bathing")
UTC = timezone.utc


def run(forecast: bool = True, today: date | None = None) -> None:
    today = today or date.today()
    start = cfg.REPORTING_START
    failed: list[str] = []            # sources the observed outputs depend on
    soft_failed: list[str] = []       # forecast-only / storm status: logged, never block outputs

    def attempt(name, fn, default, *args, bucket=failed):
        try:
            return fn(*args)
        except sources.SourceError as exc:
            log.error("%s failed: %s", name, exc)
            bucket.append(name)
            return default

    # ---- timeline ----------------------------------------------------------
    n_obs = (today - start).days
    n_fc = cfg.FORECAST_DAYS if forecast else 0
    days = [Day(start + timedelta(i), forecast=i >= n_obs) for i in range(n_obs + n_fc)]

    # ---- which days need recomputing? ---------------------------------------
    stored = storage.read_proxies(cfg.PROXIES_CSV)
    first = 0
    if stored and (today - max(stored)).days < cfg.REFRESH_DAYS:
        candidate = max(0, n_obs - cfg.REFRESH_DAYS)
        if all(days[i].date in stored for i in range(candidate)):
            first = candidate
    for d in days[:first]:
        for name, value in stored[d.date].items():
            setattr(d, name, value)
    first_date = days[first].date
    fc_end = today + timedelta(cfg.FORECAST_DAYS - 1)
    log.info("recomputing %s .. %s (%d observed, %d forecast days)", first_date,
             days[-1].date, n_obs - first, n_fc)

    # ---- fetch -------------------------------------------------------------
    rain_total, rain_peak = attempt("rain 15min", sources.fetch_rain_15min, ({}, {}),
                                    first_date, today, cfg.PEAK_15MIN_TRIGGER_MM)
    gauge_daily = attempt("rain daily", sources.fetch_rain_daily, {},
                          first_date - timedelta(31), today)
    temps = attempt("water temperature", sources.fetch_water_temp, {}, first_date, today)
    flows = attempt("rothay flow", sources.fetch_rothay_flow, {}, first_date, today)
    weather = attempt("visual crossing", sources.fetch_weather_days, {},
                      first_date - timedelta(1), fc_end if n_fc else today)
    hourly_peak = (attempt("hourly forecast", sources.fetch_hourly_peak, {}, today, fc_end,
                           cfg.FORECAST_PEAK_TRIGGER_MM, bucket=soft_failed) if n_fc else {})

    events = storage.read_overflow_events(cfg.STORM_CSV)
    spill_start = attempt("storm status", sources.fetch_current_spill, None, bucket=soft_failed)
    if spill_start:
        events = [e for e in events if e[0] != spill_start] + [(spill_start, datetime.now(UTC))]

    # daily rain for dry-day counting: gauge first, then fill its missing days from the 15-min data
    daily_rain = dict(gauge_daily)
    for day, mm in rain_total.items():
        daily_rain.setdefault(day, mm)

    # ---- fill in each day's inputs -------------------------------------------
    last_temp, last_flow = 10.0, float(cfg.ASSUMED_FLOW)  # defaults if there are no readings at all
    for d in days[first:]:
        w = weather.get(d.date, {})
        d.solar = w.get("solar", cfg.SOLAR_MONTHLY[d.date.month - 1])
        d.wind = w.get("wind", cfg.DEFAULT_WIND)
        if d.forecast:
            d.rain = w.get("precip", 0.0)
            d.peak = hourly_peak.get(d.date, 0.0)
            d.temp, d.flow = last_temp, float(cfg.ASSUMED_FLOW)
            daily_rain[d.date] = d.rain
        else:
            d.rain = rain_total.get(d.date, 0.0)
            d.peak = rain_peak.get(d.date, 0.0)
            last_temp = d.temp = temps.get(d.date, last_temp)   # no reading: carry last known
            last_flow = d.flow = flows.get(d.date, last_flow)
        d.spill = model.spill_fraction(events, d.date)
        if d.forecast and daily_rain.get(d.date - timedelta(1), 0.0) + d.rain > cfg.STORM_OVERFLOW_LIMIT_MM:
            d.spill = 1.0   # heavy rain over two days: expect an overflow
    if first > 0:           # the visitor proxy also uses the previous day's sunshine
        days[first - 1].solar = weather.get(days[first - 1].date, {}).get("solar")

    # ---- model --------------------------------------------------------------
    model.compute_proxies(days, first, daily_rain)
    measurements = storage.read_measurements(cfg.MEASUREMENTS_CSV)
    loads, reported = {}, {}
    for ind in cfg.INDICATORS:
        loads[ind.key], reported[ind.key] = model.cfu_series(days, ind, measurements)
    status = model.build_status(days, reported)

    # ---- outputs: observed ---------------------------------------------------
    obs, fut = days[:n_obs], days[n_obs:]
    storage.write_proxies(cfg.PROXIES_ERROR_CSV if failed else cfg.PROXIES_CSV, obs)
    for ind in cfg.INDICATORS:
        storage.write_cfu(cfg.DATA_DIR / ind.csv_name, ind.label, obs,
                          loads[ind.key][:n_obs], reported[ind.key][:n_obs])
    storage.write_status(cfg.STATUS_CSV, obs, status[:n_obs])

    # ---- outputs: forecast (only if everything it relies on worked) ----------
    forecast_written = bool(n_fc and not failed and not soft_failed)
    if forecast_written:
        storage.write_proxies(cfg.PROXIES_FUTURE_CSV, fut)
        for ind in cfg.INDICATORS:
            storage.write_cfu(cfg.DATA_DIR / ind.future_csv_name, ind.label, fut,
                              loads[ind.key][n_obs:], reported[ind.key][n_obs:])
        storage.write_status(cfg.STATUS_FUTURE_CSV, fut, status[n_obs:])
    elif n_fc:
        log.warning("forecast files not written (failed: %s)", ", ".join(failed + soft_failed))

    # ---- display message -----------------------------------------------------
    last = status[n_obs - 1] if n_obs else None
    if spill_start:
        storage.write_message(cfg.MESSAGE_TXT, "SPILLING")
    elif last:
        storage.write_message(cfg.MESSAGE_TXT, cfg.DISPLAY.get(last.overall, last.overall))
    # report.py relies on this: it must never show a stale or missing result as a good one
    storage.write_summary(cfg.SUMMARY_JSON, {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "today": today.isoformat(),
        "observed_through": obs[-1].date.isoformat() if obs else None,
        "observed_ok": not failed,
        "forecast_ok": forecast_written,
        "spilling_now": spill_start is not None,
        "spill_start": spill_start.isoformat() if spill_start else None,
        "spill_status_ok": "storm status" not in soft_failed,   # False = we do not know
        "failed_sources": failed + soft_failed,
    })
    if failed:
        log.error("observed data incomplete (%s): wrote %s instead of %s",
                  ", ".join(failed), cfg.PROXIES_ERROR_CSV.name, cfg.PROXIES_CSV.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--no-forecast", action="store_true", help="observed run only")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    run(forecast=not args.no_forecast)
