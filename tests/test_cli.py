"""CLI behavior tests (run via subprocess against the module)."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args, env_extra=None):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "SALAH_CONFIG": "/nonexistent/cfg.json"}
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, "-m", "salah", *args],
        capture_output=True, text=True, env=env, timeout=60,
    )


def test_help():
    r = run("--help")
    assert r.returncode == 0
    assert "prayer times" in r.stdout.lower()


def test_city_table():
    r = run("--cities")
    assert r.returncode == 0
    assert "makkah" in r.stdout


def test_missing_location_errors():
    r = run()
    assert r.returncode != 0
    assert "no location" in r.stderr


def test_json_output_shape():
    r = run("--city", "makkah", "2026-01-15", "--json")
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert set(data["times"]) == {"fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"}
    assert data["date"] == "2026-01-15"
    assert data["timezone"] == "Asia/Riyadh"


def test_custom_angles_match_an_equivalent_preset():
    args = ("--city", "london", "2026-01-15", "--json")
    r = run(*args, "--fajr-angle", "19.5", "--isha-angle", "17.5")
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["method"] == "custom"
    assert data["times"] == json.loads(run(*args, "--method", "egypt").stdout)["times"]


def test_single_angle_overrides_only_its_prayer():
    args = ("--city", "makkah", "2026-01-15", "--json")
    base = json.loads(run(*args).stdout)["times"]
    for prayer, angle in (("fajr", "25"), ("isha", "0")):
        r = run(*args, f"--{prayer}-angle", angle)
        assert r.returncode == 0, r.stderr
        times = json.loads(r.stdout)["times"]
        assert [name for name in times if times[name] != base[name]] == [prayer]
        assert times["isha"] != times["maghrib"]


def test_bad_angles_do_not_write_config(tmp_path):
    cfg = tmp_path / "config.json"
    for flag, value in (("--fajr-angle", "-1"), ("--isha-angle", "25.1"),
                        ("--fajr-angle", "nan"), ("--isha-angle", "inf")):
        r = run("--set", "--city", "london", flag, value, env_extra={"SALAH_CONFIG": str(cfg)})
        assert r.returncode != 0
        assert flag in r.stderr and "25" in r.stderr
        assert not cfg.exists()


def test_saved_angles_and_explicit_method(tmp_path):
    env = {"SALAH_CONFIG": str(tmp_path / "config.json")}
    args = ("--city", "london", "--fajr-angle", "17", "--isha-angle", "16")
    r = run("--set", *args, env_extra=env)
    assert r.returncode == 0, r.stderr
    day = ("2026-01-15", "--json")
    saved = run(*day, env_extra=env)
    assert json.loads(saved.stdout) == json.loads(run(*day, *args).stdout)
    other_city = run(*day, "--city", "makkah", env_extra=env)
    assert json.loads(other_city.stdout)["method"] == "makkah"
    override = run(*day, "--fajr-angle", "18", env_extra=env)
    assert json.loads(override.stdout)["times"]["isha"] == json.loads(saved.stdout)["times"]["isha"]
    preset = run(*day, "--method", "isna", env_extra=env)
    assert json.loads(preset.stdout)["method"] == "isna"
    assert run("--set", "--city", "london", "--method", "isna", env_extra=env).returncode == 0
    assert json.loads(run(*day, env_extra=env).stdout) == json.loads(preset.stdout)


def test_invalid_saved_angle_reports_an_error(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"city": "london", "isha_angle": "bad"}))
    r = run("--json", env_extra={"SALAH_CONFIG": str(cfg)})
    assert r.returncode != 0
    assert "--isha-angle" in r.stderr and "Traceback" not in r.stderr


def test_table_output_contains_labels():
    r = run("--city", "makkah", "2026-01-15")
    assert r.returncode == 0
    for label in ("Fajr", "Dhuhr", "Maghrib", "Isha"):
        assert label in r.stdout


def test_12h_format():
    r = run("--city", "makkah", "2026-01-15", "--format", "12h")
    assert r.returncode == 0
    assert "AM" in r.stdout and "PM" in r.stdout


def test_month_calendar():
    r = run("--city", "makkah", "--month", "2026-02", "--json")
    assert r.returncode == 0
    rows = json.loads(r.stdout)
    assert len(rows) == 28


def test_bad_offset_errors():
    r = run("--city", "makkah", "--offset", "nope=5")
    assert r.returncode != 0
    assert "bad --offset" in r.stderr


def test_set_and_reuse_location(tmp_path):
    cfg = tmp_path / "config.json"
    r = run("--set", "--city", "jeddah", env_extra={"SALAH_CONFIG": str(cfg)})
    assert r.returncode == 0, r.stderr
    assert cfg.exists()
    r = run("2026-01-15", env_extra={"SALAH_CONFIG": str(cfg)})
    assert r.returncode == 0
    assert "Jeddah" not in r.stdout  # city is stored, output shows date
    assert "Fajr" in r.stdout
