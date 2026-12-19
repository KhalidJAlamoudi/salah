"""Calculation correctness tests.

Golden values were produced with the same astronomical routine used by
PrayTimes (declination + equation of time + hour angles). Tolerance is one
minute, which covers float rounding and the 2-iteration refinement.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from salah.methods import get_method
from salah.times import PRAYERS, compute

MAKKAH = (21.4225, 39.8262, "Asia/Riyadh")
LONDON = (51.5074, -0.1278, "Europe/London")


def _times(day, place, method="makkah", madhab="shafi"):
    lat, lon, tz = place
    return compute(day, lat, lon, ZoneInfo(tz), get_method(method), madhab)


def _minutes(dt: datetime) -> int:
    return dt.hour * 60 + dt.minute


@pytest.mark.parametrize("day", [date(2026, 1, 15), date(2026, 6, 21), date(2026, 12, 21)])
def test_prayer_order_makkah(day):
    pt = _times(day, MAKKAH)
    order = [pt[n] for n in PRAYERS]
    assert order == sorted(order)


@pytest.mark.parametrize("day,expected", [
    (date(2026, 3, 20), (12, 28)),
    (date(2026, 9, 23), (12, 13)),
])
def test_equinox_solar_noon(day, expected):
    """Solar noon in Makkah at equinox is ~12:28 / ~12:13 (verified with astral)."""
    pt = _times(day, MAKKAH)
    assert abs(_minutes(pt["dhuhr"]) - (expected[0] * 60 + expected[1])) <= 2


def test_makkah_january_golden_values():
    """Cross-checked against astral: sunrise 07:01, noon 12:29:55, sunset 17:59."""
    pt = _times(date(2026, 1, 15), MAKKAH)
    expected = {"fajr": "05:40", "sunrise": "07:00", "dhuhr": "12:30",
                "asr": "15:37", "maghrib": "17:59", "isha": "19:29"}
    for name, value in expected.items():
        h, m = map(int, value.split(":"))
        assert abs(_minutes(pt[name]) - (h * 60 + m)) <= 1, name


def test_isha_is_ninety_minutes_after_maghrib_umm_al_qura():
    pt = _times(date(2026, 4, 10), MAKKAH)
    assert (_minutes(pt["isha"]) - _minutes(pt["maghrib"])) == 90


def test_hanafi_asr_is_later_than_shafi():
    day = date(2026, 2, 1)
    shafi = _times(day, MAKKAH, madhab="shafi")["asr"]
    hanafi = _times(day, MAKKAH, madhab="hanafi")["asr"]
    assert hanafi > shafi


def test_offsets_apply():
    day = date(2026, 2, 1)
    base = _times(day, MAKKAH)["dhuhr"]
    shifted = compute(day, MAKKAH[0], MAKKAH[1], ZoneInfo(MAKKAH[2]),
                      get_method("makkah"), offsets={"dhuhr": 5})["dhuhr"]
    assert (shifted - base).total_seconds() == 300


def test_high_latitude_london_summer():
    """London in June: fajr/isha still resolve and stay ordered."""
    pt = _times(date(2026, 6, 21), LONDON, method="mwl")
    order = [pt[n] for n in PRAYERS]
    assert order == sorted(order)


@pytest.mark.parametrize("rule,fajr_share,isha_share", [
    ("night-split", 18 / 60, 17 / 60),
    ("angle-based", 18 / 60, 17 / 60),
    ("seventh", 1 / 7, 1 / 7),
    ("middle", 1 / 2, 1 / 2),
])
def test_high_latitude_twilight_rules(rule, fajr_share, isha_share):
    day = date(2026, 6, 21)
    lat, lon, tz = LONDON
    pt = compute(day, lat, lon, ZoneInfo(tz), high_lat=rule)
    night = pt["sunrise"] + timedelta(days=1) - pt["maghrib"]
    assert (pt["sunrise"] - pt["fajr"]) / night == pytest.approx(fajr_share)
    assert (pt["isha"] - pt["maghrib"]) / night == pytest.approx(isha_share)
    if rule == "night-split":
        assert pt == _times(day, LONDON, "mwl")
    if rule == "middle":
        assert pt["isha"].date() == day + timedelta(days=1)


def test_default_night_split_keeps_clock_times_on_the_requested_date():
    day = date(2026, 6, 21)
    pt = compute(day, 60.2, 24.94, ZoneInfo("Europe/Helsinki"))
    assert pt["isha"].date() == day
    assert _minutes(pt["isha"]) == 16


def test_angle_based_bounds_long_twilight_even_when_angles_are_reached():
    day = date(2026, 5, 20)
    lat, lon, tz = LONDON
    base = _times(day, LONDON, "mwl")
    bounded = compute(day, lat, lon, ZoneInfo(tz), high_lat="angle-based")
    assert bounded["fajr"] > base["fajr"]
    assert bounded["isha"] < base["isha"]


def test_high_latitude_rule_preserves_fixed_isha_interval():
    lat, lon, tz = LONDON
    pt = compute(date(2026, 6, 21), lat, lon, ZoneInfo(tz), get_method("makkah"),
                 high_lat="middle")
    assert pt["isha"] - pt["maghrib"] == timedelta(minutes=90)


def test_unknown_high_latitude_rule():
    with pytest.raises(ValueError, match="unknown high-latitude rule"):
        compute(date(2026, 6, 21), 51.5, 0, ZoneInfo("Europe/London"), high_lat="other")


def test_fajr_gets_earlier_across_spring():
    """Sanity: the fajr clock time gets earlier from January to March in Makkah."""
    jan = _minutes(_times(date(2026, 1, 15), MAKKAH)["fajr"])
    mar = _minutes(_times(date(2026, 3, 15), MAKKAH)["fajr"])
    assert mar < jan
