"""Offline checks of the model against the original scripts' logic.  Run:  python test_model.py"""
import math
import random
from datetime import date, datetime, timedelta, timezone

import config as cfg
import model
from model import Day

UTC = timezone.utc


def original_dry_days(dayrain, n, report_num=0):
    """Getvalues.py's dry-day logic, transcribed (dayrain[30+k] <-> day k)."""
    dry = [0] * (n + 1)
    for i in range(report_num, n):
        dr = 0
        if dayrain[30 + i - 1] > cfg.MANURE_DRY_DAY_MM:
            for j in range(1, 30):
                if dayrain[30 + i - 1 - j] <= cfg.MANURE_DRY_DAY_MM:
                    dr += 1
                else:
                    break
        dry[i] = dr
    for i in range(report_num, n - 1):
        if dry[n - 1 - i] < dry[n - 2 - i]:
            dry[n - 1 - i] = dry[n - 2 - i]
    return dry


def test_dry_days_match_original():
    random.seed(1)
    n = 120
    start = date(2026, 1, 1)
    dayrain = [random.choice([0, 0, 0.4, 1, 3, 8, 15]) for _ in range(30 + n + 1)]
    rain = {start + timedelta(k - 30): v for k, v in enumerate(dayrain)}
    expected = original_dry_days(dayrain, n)
    for i in range(1, n):  # day 0 differs: the original had no previous day to compare with
        assert model.dry_day_index(rain, start + timedelta(i)) == expected[i], i


def test_inactivation_matches_original():
    def original(solar, temp, q10, dull, sunny):
        if solar <= cfg.K20_SUNNY_DAY * cfg.K20_SLOPE:
            k = dull
        elif solar > cfg.K20_SUNNY_DAY:
            k = sunny
        else:
            k = dull + (sunny - dull) * (solar - cfg.K20_SUNNY_DAY * cfg.K20_SLOPE) / (
                cfg.K20_SUNNY_DAY * (1 - cfg.K20_SLOPE))
        return math.exp(-1 * q10 ** ((temp - 20) / 10) * k)

    for solar in (0.5, 5, 15, 16.5, 18, 20, 25):
        for temp in (2, 10, 20):
            for ind in cfg.INDICATORS:
                want = original(solar, temp, ind.q10, ind.k20_dull, ind.k20_sunny)
                assert abs(model.inactivation(solar, temp, ind) - want) < 1e-12


def test_weighted_load_does_not_wrap():
    days = [Day(date(2026, 1, 1) + timedelta(i)) for i in range(6)]
    days[-1].drains = 1e6  # a huge value at the END must not leak into day 0..3
    for i in range(4):
        assert model.weighted_load(days, i, cfg.ECOLI) == 0


def test_adjust_roundtrip():
    for ind in cfg.INDICATORS:
        for reported in (50, 300, 2000):
            assert abs(model.adjust(model.unadjust(reported, ind), ind) - reported) < 1e-9
        assert model.adjust(0.5, ind) == 1.0


def test_spill_fraction():
    ev = [(datetime(2026, 3, 1, 18, 0, tzinfo=UTC), datetime(2026, 3, 2, 6, 0, tzinfo=UTC))]
    assert abs(model.spill_fraction(ev, date(2026, 3, 1)) - 0.25) < 1e-9
    assert abs(model.spill_fraction(ev, date(2026, 3, 2)) - 0.25) < 1e-9
    assert model.spill_fraction(ev, date(2026, 3, 3)) == 0
    both = ev + ev  # overlapping events must not exceed a full day
    assert model.spill_fraction(both, date(2026, 3, 1)) <= 1.0


def test_storm_carry():
    days = [Day(date(2026, 6, 1) + timedelta(i), wind=210, flow=10) for i in range(3)]
    days[0].spill = 1.0
    model._apply_storm(days, 0)
    assert abs(days[0].storm - cfg.STORM_CFU / 10) < 1e-6      # wind in range: converted
    assert abs(days[1].storm - cfg.STORM_CFU / 10) < 1e-6      # carried over
    assert days[2].storm == 0
    days = [Day(date(2026, 6, 1) + timedelta(i), wind=90, flow=10) for i in range(2)]
    days[0].spill = 1.0
    model._apply_storm(days, 0)
    assert days[0].storm == 0 and days[1].storm == 0           # wrong wind: nothing reaches the waterhead


def test_measurement_resets_model():
    days = [Day(date(2026, 1, 1) + timedelta(i), solar=5.0) for i in range(5)]
    meas = {days[3].date: {"ecoli": 900}}
    _, reported = model.cfu_series(days, cfg.ECOLI, meas)
    assert abs(reported[3] - 900) < 1e-6


def test_holidays():
    assert model.is_school_holiday(date(2026, 5, 4))      # bank holiday entry now matches
    assert not model.is_school_holiday(date(2026, 6, 10))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
