"""
Open-Meteo pressure-level client. Fetches a vertical temperature profile
(temperature at fixed pressure levels, translated to elevation via
geopotential height) so trail_forecast can plot how temperature changes
with elevation on a mountain, rather than just at one point.

Docs: https://open-meteo.com/en/docs (see "Pressure Level Variables")
"""
import requests

BASE_URL = "https://api.open-meteo.com/v1/forecast"

# Low-to-high altitude. 300 hPa tops out around 30,000 ft -- above any
# trail-relevant peak on Earth.
PRESSURE_LEVELS = ["1000hPa", "925hPa", "850hPa", "700hPa", "600hPa", "500hPa", "400hPa", "300hPa"]


def get_elevation_profile(lat: float, lon: float, days: int = 5) -> list[dict]:
    """
    Returns a list of per-day profiles, sorted by date:
    {"date": ..., "points": [(elevation_ft, temp_min_f, temp_max_f), ...]}.
    "points" is sorted low to high elevation. temp_min_f/temp_max_f are the
    lowest and highest reading at that elevation across the whole day (not
    just a single point in time), matching how the text report's daily
    summary is a min/max range rather than a snapshot. Elevation itself is
    taken from the day's local-noon reading, since geopotential height at
    a given pressure level barely moves hour to hour.
    Raises requests.HTTPError on a non-2xx response.
    """
    hourly_vars = [f"temperature_{lvl}" for lvl in PRESSURE_LEVELS] + [
        f"geopotential_height_{lvl}" for lvl in PRESSURE_LEVELS
    ]
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(hourly_vars),
        "forecast_days": days,
        "timezone": "auto",
        "temperature_unit": "fahrenheit",
    }
    resp = requests.get(BASE_URL, params=params, timeout=10)
    resp.raise_for_status()
    hourly = resp.json()["hourly"]

    indices_by_date: dict[str, list[int]] = {}
    noon_index_by_date: dict[str, int] = {}
    for i, t in enumerate(hourly["time"]):
        date = t[:10]
        indices_by_date.setdefault(date, []).append(i)
        if t.endswith("T12:00"):
            noon_index_by_date[date] = i

    profiles = []
    for date in sorted(indices_by_date):
        hour_indices = indices_by_date[date]
        noon_index = noon_index_by_date.get(date, hour_indices[len(hour_indices) // 2])
        points = []
        for lvl in PRESSURE_LEVELS:
            elevation_ft = hourly[f"geopotential_height_{lvl}"][noon_index] * 3.28084
            day_temps = [hourly[f"temperature_{lvl}"][i] for i in hour_indices]
            points.append((elevation_ft, min(day_temps), max(day_temps)))
        points.sort(key=lambda p: p[0])
        profiles.append({"date": date, "points": points})

    return profiles
