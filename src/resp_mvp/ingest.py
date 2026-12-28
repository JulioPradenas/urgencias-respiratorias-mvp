"""Local ingestion: normalize DEIS parquet and fetch Open-Meteo daily weather."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from resp_mvp.sources.deis import normalize_deis
from resp_mvp.sources.deis_download import PARQUET_NAME
from resp_mvp.sources.open_meteo import REGION_COORDS, fetch_weather_daily


def write_parquet(df: pd.DataFrame, path: Path) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return len(df)


def ingest_deis(
    raw_dir: Path, start_year: int
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    raw_dir = Path(raw_dir)
    raw_path = raw_dir / PARQUET_NAME
    if not raw_path.exists():
        raise FileNotFoundError(
            f"DEIS parquet not found at {raw_path}; run 'python -m resp_mvp.cli fetch-deis' first"
        )
    raw = pd.read_parquet(raw_path)
    clean, quarantine, summary = normalize_deis(raw, start_year=start_year)
    write_parquet(clean, raw_dir / "deis_clean.parquet")
    write_parquet(quarantine, raw_dir / "deis_quarantine.parquet")
    return clean, quarantine, summary


def ingest_weather(
    raw_dir: Path,
    start_year: int,
    end_date: str | None = None,
    force: bool = False,
    regions: dict[str, tuple[float, float]] | None = None,
    session=None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    raw_dir = Path(raw_dir)
    weather_path = raw_dir / "clima_diario.parquet"
    if weather_path.exists() and not force:
        daily = pd.read_parquet(weather_path)
        return daily, {"status": "cached", "rows": len(daily), "path": str(weather_path)}
    start_date = f"{start_year}-01-01"
    end = end_date or date.today().isoformat()
    coords = REGION_COORDS if regions is None else regions
    daily = fetch_weather_daily(
        start_date=start_date, end_date=end, regions=coords, session=session
    )
    write_parquet(daily, weather_path)
    return daily, {
        "status": "fetched",
        "rows": len(daily),
        "path": str(weather_path),
        "start_date": start_date,
        "end_date": end,
    }


def run_ingest(
    raw_dir: Path = Path("data/raw"),
    start_year: int = 2019,
    force_weather: bool = False,
    end_date: str | None = None,
    regions: dict[str, tuple[float, float]] | None = None,
    session=None,
) -> dict[str, Any]:
    raw_dir = Path(raw_dir)
    _, _, deis_summary = ingest_deis(raw_dir, start_year=start_year)
    weather_daily, weather_summary = ingest_weather(
        raw_dir,
        start_year=start_year,
        end_date=end_date,
        force=force_weather,
        regions=regions,
        session=session,
    )
    return {
        "deis": deis_summary,
        "weather": weather_summary,
        "weather_rows": len(weather_daily),
    }
