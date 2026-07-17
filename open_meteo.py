"""
Open-Meteo client. Free, keyless, global coverage -- used as the primary
source since it works for any trail worldwide and reports snowfall/rain
split plus freezing-level height (useful for guessing the snow line on a
mountain trail).

Docs: https://open-meteo.com/en/docs
"""
import requests

BASE_URL = "https://api.open-meteo.com/v1/forecast"


def get_forecast(lat: float, lon: float, days: int = 5) -> dict:
    """
    Returns a dict with a 'daily' list of per-day summaries:
    date, rain_mm, snowfall_cm, temp_min_f, temp_max_f, freezing_level_ft.
    Raises requests.HTTPError on a non-2xx response.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "precipitation_sum,rain_sum,snowfall_sum,temperature_2m_min,temperature_2m_max",
        "hourly": "freezing_level_height",
        "forecast_days": days,
        "timezone": "auto",
        "temperature_unit": "fahrenheit",
    }
    resp = requests.get(BASE_URL, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    daily = data["daily"]
    hourly = data["hourly"]

    # One freezing-level reading per day (local noon) is enough for a
    # daily summary; hourly times are ISO strings like "2026-07-16T12:00".
    # Open-Meteo has no unit param for freezing_level_height, so it always
    # comes back in meters -- convert to feet ourselves.
    noon_freezing_level_ft_by_date = {
        t[:10]: hourly["freezing_level_height"][i] * 3.28084
        for i, t in enumerate(hourly["time"])
        if t.endswith("T12:00")
    }

    days_out = []
    for i, date in enumerate(daily["time"]):
        days_out.append({
            "date": date,
            "rain_mm": daily["rain_sum"][i],
            "snowfall_cm": daily["snowfall_sum"][i],
            "temp_min_f": daily["temperature_2m_min"][i],
            "temp_max_f": daily["temperature_2m_max"][i],
            "freezing_level_ft": noon_freezing_level_ft_by_date.get(date),
        })
    return {"daily": days_out}
