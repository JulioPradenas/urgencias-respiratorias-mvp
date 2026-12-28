"""Weekly aggregates for DEIS respiratory emergency demand and weather."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from resp_mvp.ingest import write_parquet
from resp_mvp.sources.deis import AGE_COLUMNS, build_services_dim

WEEKLY_DEIS_COLUMNS = [
    "year",
    "epi_week",
    "week_index",
    "week_start_date",
    "health_service_code",
    "health_service_name",
    "row_kind",
    "cause_key",
    "total",
    *AGE_COLUMNS,
    "establishment_count",
]

WEEKLY_WEATHER_COLUMNS = [
    "iso_year",
    "iso_week",
    "region_name",
    "tmin_mean_c",
    "tmin_min_c",
    "tmax_mean_c",
    "tmean_mean_c",
    "precip_total_mm",
    "cold_days_le5",
    "cold_days_le2",
    "days",
]


def aggregate_deis_weekly(clean: pd.DataFrame) -> pd.DataFrame:
    if clean.empty:
        return pd.DataFrame(columns=WEEKLY_DEIS_COLUMNS)
    grouped = (
        clean.groupby(
            [
                "year",
                "epi_week",
                "week_index",
                "week_start_date",
                "health_service_code",
                "health_service_name",
                "row_kind",
                "cause_key",
            ],
            as_index=False,
        )
        .agg(
            total=("total", "sum"),
            age_under_1=("age_under_1", "sum"),
            age_1_4=("age_1_4", "sum"),
            age_5_14=("age_5_14", "sum"),
            age_15_64=("age_15_64", "sum"),
            age_65_plus=("age_65_plus", "sum"),
            establishment_count=("establishment_code", "nunique"),
        )
        .sort_values(
            [
                "week_index",
                "health_service_code",
                "row_kind",
                "cause_key",
            ]
        )
        .reset_index(drop=True)
    )
    return grouped[WEEKLY_DEIS_COLUMNS]


def aggregate_weather_weekly(daily: pd.DataFrame) -> pd.DataFrame:
    if daily.empty:
        return pd.DataFrame(columns=WEEKLY_WEATHER_COLUMNS)
    data = daily.copy()
    data["date"] = pd.to_datetime(data["date"])
    calendar = data["date"].dt.isocalendar()
    data["iso_year"] = calendar["year"].astype(int)
    data["iso_week"] = calendar["week"].astype(int)
    data["cold_day_le5"] = (data["tmin_c"] <= 5.0).astype(int)
    data["cold_day_le2"] = (data["tmin_c"] <= 2.0).astype(int)
    aggregated = (
        data.groupby(["iso_year", "iso_week", "region_name"], as_index=False)
        .agg(
            tmin_mean_c=("tmin_c", "mean"),
            tmin_min_c=("tmin_c", "min"),
            tmax_mean_c=("tmax_c", "mean"),
            tmean_mean_c=("tmean_c", "mean"),
            precip_total_mm=("precip_mm", "sum"),
            cold_days_le5=("cold_day_le5", "sum"),
            cold_days_le2=("cold_day_le2", "sum"),
            days=("date", "size"),
        )
        .sort_values(["iso_year", "iso_week", "region_name"])
        .reset_index(drop=True)
    )
    return aggregated[WEEKLY_WEATHER_COLUMNS]


def run_aggregate(
    raw_dir: Path = Path("data/raw"),
    out_dir: Path = Path("data/aggregated"),
) -> dict[str, Any]:
    raw_dir = Path(raw_dir)
    out_dir = Path(out_dir)
    clean_path = raw_dir / "deis_clean.parquet"
    weather_path = raw_dir / "clima_diario.parquet"
    if not clean_path.exists():
        raise FileNotFoundError(f"normalized DEIS not found: {clean_path}")
    if not weather_path.exists():
        raise FileNotFoundError(f"daily weather not found: {weather_path}")
    clean = pd.read_parquet(clean_path)
    weather_daily = pd.read_parquet(weather_path)

    deis_weekly = aggregate_deis_weekly(clean)
    weather_weekly = aggregate_weather_weekly(weather_daily)
    services = build_services_dim(clean)

    paths = {
        "deis_weekly_service": out_dir / "deis_weekly_service.parquet",
        "weather_weekly_region": out_dir / "weather_weekly_region.parquet",
        "health_services": out_dir / "health_services.parquet",
    }
    rows = {
        "deis_weekly_service": write_parquet(deis_weekly, paths["deis_weekly_service"]),
        "weather_weekly_region": write_parquet(
            weather_weekly, paths["weather_weekly_region"]
        ),
        "health_services": write_parquet(services, paths["health_services"]),
    }
    return {
        "tables": {
            name: {"rows": rows[name], "path": str(paths[name])}
            for name in paths
        },
        "coverage": {
            "deis_weeks": int(deis_weekly[["year", "epi_week"]].drop_duplicates().shape[0])
            if not deis_weekly.empty
            else 0,
            "deis_services": int(deis_weekly["health_service_code"].nunique())
            if not deis_weekly.empty
            else 0,
            "weather_regions": int(weather_weekly["region_name"].nunique())
            if not weather_weekly.empty
            else 0,
            "weather_weeks": int(
                weather_weekly[["iso_year", "iso_week"]].drop_duplicates().shape[0]
            )
            if not weather_weekly.empty
            else 0,
        },
    }
