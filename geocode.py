"""
Open-Meteo geocoding client. Resolves a place name (e.g. a mountain or
trailhead) to latitude/longitude so the forecast clients can be queried
without the user needing to look up coordinates themselves.

Accepts an optional ", <city or region>" suffix to disambiguate among
several same-named results by proximity, e.g. "San Antonio, LA" resolves
to the peak near Los Angeles rather than the Texas city of the same name.

Docs: https://open-meteo.com/en/docs/geocoding-api
"""
import math
import re

import requests

BASE_URL = "https://geocoding-api.open-meteo.com/v1/search"

# GeoNames feature codes for actual terrain (peaks, ridges, volcanoes, ...).
# Without this, a query like "Mount Rainier" matches the town of that name
# in Maryland before the mountain in Washington, since towns are far more
# numerous than peaks in the geocoding index.
TERRAIN_FEATURE_CODES = {"MT", "PK", "MTS", "PKS", "HLL", "VLC", "RDG", "SUM"}

MOUNT_PREFIX_RE = re.compile(r"^(mount|mt\.?)\s+", re.IGNORECASE)

# Open-Meteo's geocoder doesn't expand common city abbreviations the way
# people actually type them -- searching "LA" returns villages in Cambodia
# and Senegal, not Los Angeles. Covers a few common ones; anything else
# should be spelled out (e.g. "Los Angeles" rather than "LA").
CITY_ABBREVIATIONS = {
    "la": "Los Angeles",
    "sf": "San Francisco",
    "nyc": "New York City",
    "dc": "Washington, DC",
}

EARTH_RADIUS_MILES = 3958.8


class NotFoundError(Exception):
    """Raised when no location matches the given name."""


def _search(query: str) -> list[dict]:
    resp = requests.get(BASE_URL, params={"name": query, "count": 20}, timeout=10)
    resp.raise_for_status()
    return resp.json().get("results") or []


def _best_terrain_match(query: str, results: list[dict]) -> dict | None:
    """
    Among terrain features (peaks, ridges, ...) matching the query name
    exactly, returns the highest one -- a decent proxy for "the famous
    one" when several unrelated peaks share a name (e.g. there's a
    Matterhorn in Switzerland, New Zealand, and three US states). Returns
    None if the query didn't turn up any terrain feature at all.
    """
    query_lower = query.strip().lower()
    terrain_results = [res for res in results if res.get("feature_code") in TERRAIN_FEATURE_CODES]
    exact_terrain = [res for res in terrain_results if res["name"].lower() == query_lower]
    candidates = exact_terrain or terrain_results
    if not candidates:
        return None
    return max(candidates, key=lambda res: res.get("elevation") or 0)


def _name_variants(name: str, include_mount_forms: bool) -> list[str]:
    """
    US peaks are often indexed under their official GNIS name (e.g. "San
    Jacinto Peak") rather than the colloquial "Mount X"/bare "X" people
    actually say. Returns the alternate spellings worth trying, always
    starting with the literal name itself.
    """
    base = MOUNT_PREFIX_RE.sub("", name).strip()
    stripped = base if base and base.lower() != name.strip().lower() else None

    variants = [name]
    if stripped:
        variants += [f"{stripped} Peak", f"{stripped} Mountain"]
    elif include_mount_forms:
        # No "Mount"/"Mt" prefix to strip -- only worth guessing at
        # mountain-style spellings when a disambiguating hint is present,
        # otherwise a bare "San Antonio" would aggressively second-guess
        # every plain place name as a possible peak.
        variants += [f"Mount {name}", f"{name} Peak", f"{name} Mountain"]
    return variants


def _distance_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def _resolve_by_proximity(name: str, hint: str) -> dict | None:
    """
    Resolves name to whichever terrain candidate (across all its name
    variants) sits closest to the hint location. Returns None if the hint
    itself can't be located, or no terrain candidate turns up anywhere,
    so the caller can fall back to the ordinary hint-less resolution.
    """
    hint_query = CITY_ABBREVIATIONS.get(hint.strip().lower(), hint)
    hint_results = _search(hint_query)
    if not hint_results:
        return None
    hint_lat, hint_lon = hint_results[0]["latitude"], hint_results[0]["longitude"]

    pool = []
    for variant in _name_variants(name, include_mount_forms=True):
        pool.extend(res for res in _search(variant) if res.get("feature_code") in TERRAIN_FEATURE_CODES)
    if not pool:
        return None
    return min(pool, key=lambda res: _distance_miles(res["latitude"], res["longitude"], hint_lat, hint_lon))


def geocode(name: str) -> dict:
    """
    Returns the best-matching location: name, latitude, longitude,
    elevation_ft, country, admin1 (state/province). Prefers actual
    terrain features (peaks, ridges, ...) over populated places, parks,
    or other non-summit features sharing the same name.

    name may include a ", <city or region>" suffix to disambiguate among
    several same-named results by proximity, e.g. "San Antonio, LA".

    Raises NotFoundError if nothing matches.
    """
    base_name, _, hint = name.partition(",")
    base_name = base_name.strip()
    hint = hint.strip()

    r = _resolve_by_proximity(base_name, hint) if hint else None

    if r is None:
        first_results = _search(base_name)
        r = _best_terrain_match(base_name, first_results) if first_results else None

        if r is None:
            for variant in _name_variants(base_name, include_mount_forms=False)[1:]:
                r = _best_terrain_match(variant, _search(variant))
                if r is not None:
                    break

        if r is None:
            if not first_results:
                raise NotFoundError(f"No location found for '{name}'.")
            # Nothing terrain-like turned up anywhere -- fall back to the
            # top hit for the original query rather than failing outright.
            r = first_results[0]

    elevation_m = r.get("elevation")
    return {
        "name": r["name"],
        "latitude": r["latitude"],
        "longitude": r["longitude"],
        "elevation_ft": elevation_m * 3.28084 if elevation_m is not None else None,
        "country": r.get("country"),
        "admin1": r.get("admin1"),
    }
