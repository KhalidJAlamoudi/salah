"""Prayer time calculation.

Implements the standard astronomical method used by PrayTimes/Diyanet-style
calculators: solar declination and equation of time, hour angles for dawn/dusk
twilight, and shadow-based Asr. No network access required.

All user-facing times are returned in the timezone of the requested date.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from .methods import Method, get_method

PRAYERS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")
HIGH_LAT_RULES = ("night-split", "angle-based", "seventh", "middle")


def _fix_angle(angle: float) -> float:
    return angle - 360.0 * math.floor(angle / 360.0)


def _fix_hour(hour: float) -> float:
    return hour - 24.0 * math.floor(hour / 24.0)


def _julian(year: int, month: int, day: int) -> float:
    if month <= 2:
        year -= 1
        month += 12
    a = math.floor(year / 100)
    b = 2 - a + math.floor(a / 4)
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
    )


@dataclass(frozen=True)
class _Sun:
    declination: float
    equation: float


def _sun_position(jd: float) -> _Sun:
    d = jd - 2451545.0
    g = _fix_angle(357.529 + 0.98560028 * d)
    q = _fix_angle(280.459 + 0.98564736 * d)
    l = _fix_angle(q + 1.915 * math.sin(math.radians(g)) + 0.020 * math.sin(math.radians(2 * g)))
    e = 23.439 - 0.00000036 * d
    ra = math.degrees(
        math.atan2(
            math.cos(math.radians(e)) * math.sin(math.radians(l)),
            math.cos(math.radians(l)),
        )
    ) / 15.0
    eqt = q / 15.0 - _fix_hour(ra)
    decl = math.degrees(math.asin(math.sin(math.radians(e)) * math.sin(math.radians(l))))
    return _Sun(declination=decl, equation=eqt)


def _mid_day(jd: float, t: float) -> float:
    return _fix_hour(12.0 - _sun_position(jd + t).equation)


def _sun_angle_time(jd: float, lat: float, angle: float, t: float, before_noon: bool) -> Optional[float]:
    decl = _sun_position(jd + t).declination
    noon = _mid_day(jd, t)
    numerator = -math.sin(math.radians(angle)) - math.sin(math.radians(decl)) * math.sin(
        math.radians(lat)
    )
    denominator = math.cos(math.radians(decl)) * math.cos(math.radians(lat))
    ratio = numerator / denominator
    if abs(ratio) > 1.0:
        return None  # sun never reaches the angle on this date
    offset = math.degrees(math.acos(ratio)) / 15.0
    return noon - offset if before_noon else noon + offset


def _asr_time(jd: float, lat: float, shadow_factor: float, t: float) -> Optional[float]:
    decl = _sun_position(jd + t).declination
    angle = -math.degrees(math.atan(1.0 / (shadow_factor + math.tan(math.radians(abs(lat - decl))))))
    return _sun_angle_time(jd, lat, angle, t, before_noon=False)


@dataclass
class PrayerTimes:
    date: date
    times: dict

    def __getitem__(self, name: str) -> datetime:
        return self.times[name]

    def items(self):
        return self.times.items()

    def next_prayer(self, now: datetime) -> Optional[tuple]:
        """Return (name, datetime) of the next prayer after `now`, if any."""
        for name in ("fajr", "dhuhr", "asr", "maghrib", "isha"):
            if self.times[name] > now:
                return name, self.times[name]
        return None


def _to_datetime(day: date, hours: float, tz: ZoneInfo) -> datetime:
    base = datetime.combine(day, time(0, 0), tzinfo=tz)
    return base + timedelta(hours=hours)


def _twilight_interval(night: float, angle: float, rule: str) -> float:
    if rule == "middle":
        return night / 2
    if rule == "seventh":
        return night / 7
    return night * angle / 60.0


def compute(
    day: date,
    lat: float,
    lon: float,
    tz: ZoneInfo,
    method: Method = None,
    madhab: str = "shafi",
    offsets: Optional[dict] = None,
    high_lat: str = "night-split",
) -> PrayerTimes:
    """Compute prayer times for one day at (lat, lon) in timezone `tz`."""
    if high_lat not in HIGH_LAT_RULES:
        raise ValueError(f"unknown high-latitude rule {high_lat!r}")
    method = method or get_method("mwl")
    offsets = offsets or {}

    jd = _julian(day.year, day.month, day.day) - lon / (15.0 * 24.0)

    # initial estimates (fractions of a day), refined twice
    seeds = {
        "fajr": 5 / 24,
        "sunrise": 6 / 24,
        "dhuhr": 12 / 24,
        "asr": 13 / 24,
        "maghrib": 18 / 24,
        "isha": 18 / 24,
    }
    raw = {}
    for _ in range(2):
        raw["fajr"] = _sun_angle_time(jd, lat, method.fajr_angle, seeds["fajr"], True)
        raw["sunrise"] = _sun_angle_time(jd, lat, 0.833, seeds["sunrise"], True)
        raw["dhuhr"] = _mid_day(jd, seeds["dhuhr"])
        raw["asr"] = _asr_time(jd, lat, 2.0 if madhab == "hanafi" else 1.0, seeds["asr"])
        raw["maghrib"] = (
            _sun_angle_time(jd, lat, method.maghrib_angle, seeds["maghrib"], False)
            if method.maghrib_angle
            else None
        )
        raw["isha"] = (
            _sun_angle_time(jd, lat, method.isha_angle, seeds["isha"], False)
            if method.isha_angle
            else None
        )
        seeds = {k: (_fix_hour(v) / 24.0 if v is not None else seeds[k]) for k, v in raw.items()}

    sunset = _sun_angle_time(jd, lat, 0.833, seeds["maghrib"], False)
    if sunset is None or raw["sunrise"] is None:
        raise ValueError(f"{day}: high-latitude rules require both sunrise and sunset")

    # Maghrib defaults to sunset; methods may use an angle or fixed minutes instead
    if raw["maghrib"] is None:
        raw["maghrib"] = sunset
    if method.maghrib_minutes is not None:
        raw["maghrib"] = sunset + method.maghrib_minutes / 60.0
    if method.isha_minutes is not None:
        raw["isha"] = raw["maghrib"] + method.isha_minutes / 60.0

    # shift from solar to local clock time
    utc_offset = tz.utcoffset(datetime(day.year, day.month, day.day)) or timedelta()
    offset_hours = utc_offset.total_seconds() / 3600.0
    for name, hours in raw.items():
        if hours is not None:
            raw[name] = hours + offset_hours - lon / 15.0

    # Angle-based also caps long twilight when the sun reaches the angle.
    sunrise_h, sunset_h = raw["sunrise"], sunset + offset_hours - lon / 15.0
    night = sunrise_h + 24.0 - sunset_h
    adjusted = set()
    dawn = sunrise_h - _twilight_interval(night, method.fajr_angle, high_lat)
    if raw["fajr"] is None or (high_lat == "angle-based" and raw["fajr"] < dawn):
        raw["fajr"] = dawn
        adjusted.add("fajr")
    if method.isha_minutes is None and method.isha_angle is not None:
        dusk = sunset_h + _twilight_interval(night, method.isha_angle, high_lat)
        if raw["isha"] is None or (high_lat == "angle-based" and raw["isha"] > dusk):
            raw["isha"] = dusk
            adjusted.add("isha")

    # user minute offsets
    for name, minutes in offsets.items():
        if name in raw and raw[name] is not None:
            raw[name] += minutes / 60.0

    times = {}
    for name in PRAYERS:
        # Keep legacy dates for night-split. New estimates can cross midnight.
        hours = raw[name]
        if high_lat == "night-split" or name not in adjusted:
            hours %= 24.0
        dt = _to_datetime(day, hours, tz)
        times[name] = dt
    return PrayerTimes(date=day, times=times)
