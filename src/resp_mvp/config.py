"""Configuration loaded from environment variables and local .env."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    bigquery_project: str | None
    bigquery_location: str
    start_year: int


def _read_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
    return values


def _optional(env: Mapping[str, str], key: str) -> str | None:
    value = env.get(key, "").strip()
    return value or None


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    if environ is None:
        env: Mapping[str, str] = {**_read_dotenv(Path(".env")), **os.environ}
    else:
        env = environ
    raw_start = env.get("START_YEAR", "2019").strip()
    start_year = int(raw_start) if raw_start else 2019
    if not 2014 <= start_year <= 2030:
        raise ValueError(f"START_YEAR={start_year} must be between 2014 and 2030")
    return Settings(
        bigquery_project=_optional(env, "BIGQUERY_PROJECT"),
        bigquery_location=env.get("BIGQUERY_LOCATION", "US").strip() or "US",
        start_year=start_year,
    )
