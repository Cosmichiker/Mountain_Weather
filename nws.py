"""
National Weather Service (NWS) client. Free, keyless, US-only. Used as a
secondary source for its human-written forecast text (e.g. "rain changing
to snow above 6000 ft"), which is often more specific about trail-relevant
detail than a raw numeric model.

Docs: https://www.weather.gov/documentation/services-web-api
"""
import requests

BASE_URL = "https://api.weather.gov"
# NWS asks API consumers to identify themselves via User-Agent.
HEADERS = {"User-Agent": "Weather_App (personal trail-conditions tool)"}


class NotCoveredError(Exception):
    """Raised when the coordinates fall outside NWS coverage (non-US)."""


def get_forecast(lat: float, lon: float, periods: int = 6) -> list[dict]:
    """
    Returns a list of forecast periods: name, short_forecast,
    detailed_forecast, temperature_f, precipitation_probability_pct.
    Raises NotCoveredError if the point isn't covered by NWS.
    Raises requests.HTTPError on other non-2xx responses.
    """
    points_resp = requests.get(f"{BASE_URL}/points/{lat},{lon}", headers=HEADERS, timeout=10)
    if points_resp.status_code == 404:
        raise NotCoveredError(f"NWS has no coverage for ({lat}, {lon}) -- US only.")
    points_resp.raise_for_status()
    forecast_url = points_resp.json()["properties"]["forecast"]

    forecast_resp = requests.get(forecast_url, headers=HEADERS, timeout=10)
    forecast_resp.raise_for_status()
    all_periods = forecast_resp.json()["properties"]["periods"]

    return [
        {
            "name": p["name"],
            "short_forecast": p["shortForecast"],
            "detailed_forecast": p["detailedForecast"],
            "temperature_f": p["temperature"],
            "precipitation_probability_pct": (p.get("probabilityOfPrecipitation") or {}).get("value"),
        }
        for p in all_periods[:periods]
    ]
