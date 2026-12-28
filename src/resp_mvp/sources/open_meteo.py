"""Open-Meteo historical weather client (free, no API key)."""

from __future__ import annotations

import time
from collections.abc import Mapping

import pandas as pd

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY_VARIABLES = (
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "precipitation_sum",
)

# Exact DEIS region names mapped to a representative city coordinate.
REGION_COORDS: dict[str, tuple[float, float]] = {
    "Arica Parinacota": (-18.4783, -70.3126),
    "Tarapacá": (-20.2133, -70.1503),
    "Antofagasta": (-23.6509, -70.3975),
    "Atacama": (-27.3667, -70.3322),
    "Coquimbo": (-29.9533, -71.3436),
    "Valparaíso": (-33.0472, -71.6127),
    "Metropolitana de Santiago": (-33.4489, -70.6693),
    "Libertador Gral. B. O'Higgins": (-34.1708, -70.7444),
    "Maule": (-35.4264, -71.6554),
    "Ñuble": (-36.6066, -72.1034),
    "Biobío": (-36.8270, -73.0498),
    "La Araucanía": (-38.7359, -72.5904),
    "Los Ríos": (-39.8142, -73.2459),
    "Los Lagos": (-41.4693, -72.9424),
    "Aysén del General Carlos Ibañez del Campo": (-45.5712, -72.0685),
    "Magallanes y de la Antártica Chilena": (-53.1548, -70.9113),
}


def _parse_location(region: str, payload: dict) -> pd.DataFrame:
    daily = payload["daily"]
    return pd.DataFrame(
        {
            "region_name": region,
            "date": pd.to_datetime(daily["time"]),
            "tmax_c": daily["temperature_2m_max"],
            "tmin_c": daily["temperature_2m_min"],
            "tmean_c": daily["temperature_2m_mean"],
            "precip_mm": daily["precipitation_sum"],
        }
    )


def fetch_weather_daily(
    start_date: str,
    end_date: str,
    regions: Mapping[str, tuple[float, float]] | None = None,
    session=None,
    timeout: float = 60.0,
    retries: int = 4,
) -> pd.DataFrame:
    """Fetch daily weather for all regions in one batched Open-Meteo call."""
    import requests

    coords = REGION_COORDS if regions is None else regions
    region_items = list(coords.items())
    params = {
        "latitude": ",".join(str(lat) for _, (lat, _) in region_items),
        "longitude": ",".join(str(lon) for _, (_, lon) in region_items),
        "start_date": start_date,
        "end_date": end_date,
        "daily": ",".join(DAILY_VARIABLES),
        "timezone": "America/Santiago",
    }
    http = session or requests.Session()
    last_error: Exception | None = None
    payload = None
    for attempt in range(retries):
        try:
            response = http.get(ARCHIVE_URL, params=params, timeout=timeout)
            if response.status_code == 429 or response.status_code >= 500:
                raise RuntimeError(f"HTTP {response.status_code}")
            response.raise_for_status()
            payload = response.json()
            break
        except Exception as exc:  # noqa: BLE001 - retry transient HTTP/network errors
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(2.0 * (attempt + 1))
    if payload is None:
        raise RuntimeError(f"Open-Meteo failed: {last_error}")
    if isinstance(payload, dict):
        payload = [payload]
    if len(payload) != len(region_items):
        raise RuntimeError(
            f"Open-Meteo returned {len(payload)} locations, expected {len(region_items)}"
        )
    frames = [
        _parse_location(region, item)
        for (region, _), item in zip(region_items, payload, strict=True)
    ]
    result = pd.concat(frames, ignore_index=True)
    result["date"] = pd.to_datetime(result["date"])
    return result.sort_values(["region_name", "date"]).reset_index(drop=True)
