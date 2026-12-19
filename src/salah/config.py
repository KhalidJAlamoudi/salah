"""Persistent config in ~/.config/salah/config.json (or $SALAH_CONFIG)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


@dataclass
class Config:
    lat: Optional[float] = None
    lon: Optional[float] = None
    city: Optional[str] = None
    tz: Optional[str] = None
    method: Optional[str] = None
    madhab: str = "shafi"
    format: str = "24h"  # "24h" or "12h"
    offsets: Optional[dict] = None
    fajr_angle: Optional[float] = None
    isha_angle: Optional[float] = None


def config_path() -> Path:
    override = os.environ.get("SALAH_CONFIG")
    if override:
        return Path(override)
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "salah" / "config.json"


def load() -> Config:
    path = config_path()
    if not path.exists():
        return Config()
    try:
        data = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return Config()
    known = {f for f in Config.__dataclass_fields__}
    return Config(**{k: v for k, v in data.items() if k in known})


def save(config: Config) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(config), indent=2) + "\n")
    return path
