"""Calculation methods.

Angles are degrees below the horizon. `isha_minutes` / `maghrib_minutes`
use fixed intervals after sunset instead of an angle (used by Makkah, Qatar).
Angle sets follow the widely published PrayTimes convention.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, Optional


@dataclass(frozen=True)
class Method:
    key: str
    name: str
    fajr_angle: float
    isha_angle: Optional[float]
    isha_minutes: Optional[int] = None
    maghrib_angle: Optional[float] = None
    maghrib_minutes: Optional[int] = None

    def with_angles(self, fajr: Optional[float], isha: Optional[float]) -> Method:
        """Override only the requested angles, retaining other preset rules."""
        if fajr is None and isha is None:
            return self
        return replace(
            self, key="custom", name="Custom",
            fajr_angle=self.fajr_angle if fajr is None else fajr,
            isha_angle=self.isha_angle if isha is None else isha,
            isha_minutes=self.isha_minutes if isha is None else None,
        )


METHODS: Dict[str, Method] = {
    "mwl": Method("mwl", "Muslim World League", 18.0, 17.0),
    "isna": Method("isna", "Islamic Society of North America", 15.0, 15.0),
    "egypt": Method("egypt", "Egyptian General Authority of Survey", 19.5, 17.5),
    "makkah": Method("makkah", "Umm al-Qura, Makkah", 18.5, None, isha_minutes=90),
    "karachi": Method("karachi", "University of Islamic Sciences, Karachi", 18.0, 18.0),
    "dubai": Method("dubai", "Dubai", 18.2, 18.2),
    "kuwait": Method("kuwait", "Kuwait", 18.0, 17.5),
    "qatar": Method("qatar", "Qatar", 18.0, None, isha_minutes=90),
    "singapore": Method("singapore", "Singapore (MUIS)", 20.0, 18.0),
    "turkey": Method("turkey", "Turkey (Diyanet)", 18.0, 17.0),
    "tehran": Method("tehran", "Tehran", 17.7, 14.0, maghrib_angle=4.5),
}

MADHABS = ("shafi", "hanafi")


def get_method(key: str) -> Method:
    try:
        return METHODS[key]
    except KeyError:
        raise ValueError(
            f"Unknown method {key!r}. Choose from: {', '.join(sorted(METHODS))}"
        ) from None
