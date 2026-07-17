"""
Open-Meteo elevation-downscaled precipitation client. Precipitation isn't
a per-pressure-level quantity the way temperature is, so instead of a
vertical atmospheric profile, this samples the daily forecast at several
elevations between sea level and the peak's own summit using Open-Meteo's
per-request elevation override -- capturing the orographic effect where a
mountain's base and summit see meaningfully different totals.

Docs: https://open-meteo.com/en/docs (see the "elevation" parameter)
"""
import requests

BASE_URL = "https://api.open-meteo.com/v1/forecast"

# Fraction of the summit's elevation to sample at, low to high.
ELEVATION_FRACTIONS = [0.0, 0.25, 0.5, 0.75, 1.0]

METERS_PER_FOOT = 1 / 3.28084


def get_precipitation_profile(lat: float, lon: float, summit_ft: float, days: int = 5) -> list[dict]:
    """
    Returns a list of per-day profiles, sorted by date:
    {"date": ..., "points": [(elevation_ft, precip_mm), ...]}.
    "points" is sorted low to high elevation.
    Raises requests.HTTPError on a non-2xx response.
    """
    points_by_date: dict[str, list[tuple[float, float]]] = {}

    for fraction in ELEVATION_FRACTIONS:
        elevation_ft = summit_ft * fraction
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "precipitation_sum",
            "forecast_days": days,
            "timezone": "auto",
            "elevation": elevation_ft * METERS_PER_FOOT,
        }
        resp = requests.get(BASE_URL, params=params, timeout=10)
        resp.raise_for_status()
        daily = resp.json()["daily"]
        for date, precip_mm in zip(daily["time"], daily["precipitation_sum"]):
            points_by_date.setdefault(date, []).append((elevation_ft, precip_mm))

    profiles = []
    for date in sorted(points_by_date):
        points = sorted(points_by_date[date], key=lambda p: p[0])
        profiles.append({"date": date, "points": points})

    return profiles
