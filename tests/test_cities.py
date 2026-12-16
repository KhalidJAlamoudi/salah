"""Built-in city table tests: every entry must be usable as-is."""

from zoneinfo import ZoneInfo

from salah.cities import CITIES
from salah.methods import METHODS

NEW_CITIES = {
    "taif", "tabuk", "buraydah", "sharjah", "salalah", "casablanca",
    "tunis", "algiers", "delhi", "lucknow", "surabaya", "bandung",
    "madrid", "manchester", "amsterdam", "lagos", "nairobi",
    "cape-town", "houston", "los-angeles", "montreal",
}


def test_new_cities_are_present():
    assert NEW_CITIES <= CITIES.keys()


def test_every_city_entry_is_valid():
    for slug, (lat, lon, tz, method) in CITIES.items():
        assert slug == slug.lower() and " " not in slug, slug
        assert -90 <= lat <= 90, slug
        assert -180 <= lon <= 180, slug
        ZoneInfo(tz)  # raises if the timezone name is unknown
        assert method in METHODS, slug
