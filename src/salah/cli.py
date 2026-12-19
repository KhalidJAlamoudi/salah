"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import __version__
from .cities import CITIES
from .cli_shared import LABELS, fmt_time
from .config import Config, load, save
from .methods import MADHABS, METHODS, get_method
from .times import compute
from .watch import notify, run_watch, upcoming


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid date {value!r}, expected YYYY-MM-DD") from None


def _fmt(dt: datetime, fmt: str) -> str:
    return fmt_time(dt, fmt)


def _load_tz(name):
    if name:
        try:
            return ZoneInfo(name)
        except Exception:
            raise SystemExit(f"error: unknown timezone {name!r}") from None
    # system timezone: /etc/localtime symlink, then TZ, then fixed offset
    import os

    try:
        target = os.path.realpath("/etc/localtime")
        marker = "zoneinfo/"
        if marker in target:
            return ZoneInfo(target.split(marker, 1)[1])
    except OSError:
        pass
    env = os.environ.get("TZ")
    if env:
        try:
            return ZoneInfo(env)
        except Exception:
            pass
    return datetime.now().astimezone().tzinfo


def _parse_offsets(raw):
    offsets = {}
    for item in raw or []:
        try:
            name, minutes = item.split("=", 1)
            if name not in LABELS:
                raise KeyError
            offsets[name] = int(minutes)
        except (ValueError, KeyError):
            raise SystemExit(
                f"error: bad --offset {item!r}, expected e.g. fajr=2 (one of {', '.join(LABELS)})"
            ) from None
    return offsets


def _angles(args, config: Config):
    fajr, isha = args.fajr_angle, args.isha_angle
    if args.method is None and args.city in (None, config.city):
        if fajr is None:
            fajr = config.fajr_angle
        if isha is None:
            isha = config.isha_angle
    for flag, value in (("--fajr-angle", fajr), ("--isha-angle", isha)):
        if value is not None and (type(value) not in (int, float) or not 0 <= value <= 25):
            raise SystemExit(f"error: {flag} must be between 0 and 25 degrees")
    return fajr, isha


def _resolve(args, config: Config):
    """Return (lat, lon, tz_name, method, madhab)."""
    if (args.lat is None) != (args.lon is None):
        raise SystemExit("error: --lat and --lon must be given together")

    lat, lon, tz_name, method = args.lat, args.lon, args.tz, args.method

    city = args.city or config.city
    if lat is None and city:
        if city not in CITIES:
            raise SystemExit(
                f"error: unknown city {city!r}. Run 'salah --cities' for the list, "
                "or pass --lat/--lon."
            )
        lat, lon, city_tz, city_method = CITIES[city]
        tz_name = tz_name or city_tz
        method = args.method or (config.method if args.city is None else None) or city_method

    if lat is None:
        lat, lon = config.lat, config.lon
        tz_name = tz_name or config.tz
        method = method or config.method

    if lat is None or lon is None:
        raise SystemExit(
            "error: no location. Pass --lat/--lon, --city, or run "
            "'salah --set --city makkah' once."
        )

    tz_name = tz_name or config.tz
    method = method or config.method or "mwl"
    madhab = args.madhab or config.madhab or "shafi"

    if madhab not in MADHABS:
        raise SystemExit(f"error: unknown madhab {madhab!r}, use one of {', '.join(MADHABS)}")
    try:
        method_obj = get_method(method).with_angles(*_angles(args, config))
    except ValueError as exc:
        raise SystemExit(f"error: {exc}") from None
    return float(lat), float(lon), tz_name, method_obj, madhab


def _fmt_mode(args, config: Config) -> str:
    fmt = args.format or config.format or "24h"
    if fmt in ("12", "12h"):
        return "12h"
    if fmt in ("24", "24h"):
        return "24h"
    raise SystemExit("error: --format must be 12h or 24h")


def _hijri(day: date) -> str:
    try:
        from hijridate import Gregorian
        h = Gregorian(day.year, day.month, day.day).to_hijri()
        return f"{h.day} {h.month_name()} {h.year} AH"
    except Exception:
        return ""


def _print_table(pt, method_name: str, fmt: str, tz) -> None:
    print(f"{pt.date.isoformat()}  ({getattr(tz, 'key', str(tz))})  method: {method_name}")
    print("─" * 34)
    for name, dt in pt.items():
        print(f"{LABELS[name]:<8} {_fmt(dt, fmt):>6}")
    hijri = _hijri(pt.date)
    if hijri:
        print(f"\n{hijri}")


def _next_line(pt, now: datetime, fmt: str) -> str:
    for name in ("fajr", "dhuhr", "asr", "maghrib", "isha"):
        dt = pt[name]
        if dt > now:
            delta = dt - now
            mins = int(delta.total_seconds() // 60)
            h, m = divmod(mins, 60)
            left = f"{h}h {m:02d}m" if h else f"{m}m"
            return f"next: {LABELS[name]} at {_fmt(dt, fmt)} (in {left})"
    return "next: Fajr tomorrow"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="salah",
        description="Offline prayer times. Give --lat/--lon or --city, or save a "
                    "location once with --set; then just run 'salah'.",
        epilog="Examples:\n"
               "  salah --city makkah\n"
               "  salah --lat 21.42 --lon 39.83 --method makkah\n"
               "  salah --set --city jeddah --method makkah\n"
               "  salah --next --json\n"
               "  salah --watch\n"
               "  salah --month 2026-03\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("date", nargs="?", type=_parse_date, help="date to show (YYYY-MM-DD, default: today)")
    p.add_argument("--lat", type=float, help="latitude")
    p.add_argument("--lon", type=float, help="longitude")
    p.add_argument("--city", help="built-in city name (see --cities)")
    p.add_argument("--tz", help="IANA timezone, e.g. Asia/Riyadh (default: system)")
    p.add_argument("--method", "-m", help=f"calculation method: {', '.join(sorted(METHODS))}")
    p.add_argument("--fajr-angle", type=float, metavar="DEG", help="override Fajr angle (0 to 25 degrees)")
    p.add_argument("--isha-angle", type=float, metavar="DEG", help="override Isha angle (0 to 25 degrees)")
    p.add_argument("--madhab", help="asr shadow length: shafi (default) or hanafi")
    p.add_argument("--format", "-f", help="12h or 24h output")
    p.add_argument("--offset", action="append", metavar="PRAYER=MIN",
                   help="shift one prayer by minutes, e.g. fajr=2 (repeatable)")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--next", action="store_true", help="countdown to the next prayer")
    p.add_argument("--watch", action="store_true",
                   help="live countdown; announces prayers as they arrive (Ctrl+C to stop)")
    p.add_argument("--no-notify", action="store_true",
                   help="with --watch, don't send desktop notifications")
    p.add_argument("--month", metavar="YYYY-MM", help="month calendar")
    p.add_argument("--set", action="store_true", help="save location/settings as defaults")
    p.add_argument("--show-config", action="store_true", help="print stored config")
    p.add_argument("--cities", action="store_true", help="list built-in cities")
    p.add_argument("--version", action="version", version=f"salah {__version__}")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    config = load()

    if args.cities:
        print("\n".join(sorted(CITIES)))
        return 0
    if args.show_config:
        print(json.dumps(config.__dict__, indent=2))
        return 0

    if args.set:
        config.fajr_angle, config.isha_angle = _angles(args, config)
        if args.city:
            if args.city not in CITIES:
                raise SystemExit(f"error: unknown city {args.city!r}; see --cities")
        if args.lat is not None:
            config.lat, config.lon = args.lat, args.lon
            config.city = args.city
        elif args.city:
            config.city = args.city
            config.lat = config.lon = None
        else:
            raise SystemExit("error: --set needs --city or --lat/--lon")
        config.method = args.method or config.method
        config.madhab = args.madhab or config.madhab
        config.tz = args.tz or config.tz
        if args.offset:
            config.offsets = _parse_offsets(args.offset)
        path = save(config)
        print(f"saved {path}")
        return 0

    lat, lon, tz_name, method_obj, madhab = _resolve(args, config)
    fmt = _fmt_mode(args, config)
    tz = _load_tz(tz_name)
    offsets = dict(config.offsets or {})
    offsets.update(_parse_offsets(args.offset))
    today = datetime.now(tz).date()
    day = args.date or today
    now = datetime.now(tz)

    if args.month:
        year, month = map(int, args.month.split("-"))
        if not 1 <= month <= 12:
            raise SystemExit("error: month must be 01-12")
        first = date(year, month, 1)
        nxt = date(year + (month == 12), month % 12 + 1, 1)
        rows = []
        d = first
        while d < nxt:
            pt = compute(d, lat, lon, tz, method_obj, madhab, offsets)
            rows.append({"date": d.isoformat(),
                         **{k: _fmt(v, fmt) for k, v in pt.items()}})
            d += timedelta(days=1)
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        print(f"{first.strftime('%B %Y')}  method: {method_obj.name}")
        print(f"{'date':<12}" + "".join(f"{LABELS[k][:4]:>6}" for k in LABELS))
        for row in rows:
            print(f"{row['date']:<12}" + "".join(f"{row[k]:>6}" for k in LABELS))
        return 0

    if args.watch:
        def compute_for_day(d):
            return compute(d, lat, lon, tz, method_obj, madhab, offsets)

        stream = sys.stdout
        try:
            run_watch(
                upcoming(datetime.now(tz), compute_for_day),
                clock=lambda: datetime.now(tz),
                sleep=lambda seconds: __import__("time").sleep(seconds),
                stream=stream,
                fmt=fmt,
                notify_fn=None if args.no_notify else notify,
            )
        except KeyboardInterrupt:
            stream.write("\n")
            stream.flush()
        return 0

    pt = compute(day, lat, lon, tz, method_obj, madhab, offsets)

    if args.next:
        target_day, target_pt = day, pt
        if day == today and not any(target_pt[n] > now for n in ("fajr", "dhuhr", "asr", "maghrib", "isha")):
            target_day = today + timedelta(days=1)
            target_pt = compute(target_day, lat, lon, tz, method_obj, madhab, offsets)
        name = next(n for n in ("fajr", "dhuhr", "asr", "maghrib", "isha") if target_pt[n] > now)
        dt = target_pt[name]
        if args.json:
            print(json.dumps({"prayer": name, "time": dt.isoformat(), "label": LABELS[name]}))
        else:
            mins = int((dt - now).total_seconds() // 60)
            h, m = divmod(mins, 60)
            print(f"next: {LABELS[name]} at {_fmt(dt, fmt)} (in {h}h {m:02d}m)" if h
                  else f"next: {LABELS[name]} at {_fmt(dt, fmt)} (in {m}m)")
        return 0

    if args.json:
        payload = {"date": pt.date.isoformat(), "timezone": tz.key,
                   "method": method_obj.key, "madhab": madhab,
                   "times": {k: v.isoformat() for k, v in pt.items()}}
        hijri = _hijri(pt.date)
        if hijri:
            payload["hijri"] = hijri
        print(json.dumps(payload, indent=2))
        return 0

    _print_table(pt, method_obj.name, fmt, tz)
    if day == today:
        print()
        print(_next_line(pt, now, fmt))
    return 0


if __name__ == "__main__":
    sys.exit(main())
