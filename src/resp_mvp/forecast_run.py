"""Run probabilistic backtest, persist outputs and optionally load to BigQuery."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from resp_mvp.bigquery_store import load_parquet_to_table
from resp_mvp.dataset import load_gold_frame
from resp_mvp.forecast import (
    DEFAULT_HORIZONS,
    DEFAULT_QUANTILES,
    forecast_backtest_calibrated,
    metrics_to_frame,
)
from resp_mvp.ingest import write_parquet


def run_forecast(
    project: str | None = None,
    data_dir: Path = Path("data"),
    export_dir: Path = Path("exports") / "tableau",
    client: Any = None,
    holdout_weeks: int = 52,
    calibration_weeks: int = 52,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    quantiles: tuple[float, ...] = DEFAULT_QUANTILES,
    seed: int = 42,
    backend: str = "auto",
    location: str = "US",
    upload: bool = True,
) -> dict[str, Any]:
    if not project:
        raise ValueError("BIGQUERY_PROJECT or --project is required")
    gold = load_gold_frame(project=project, client=client)
    forecast, metrics, comparison = forecast_backtest_calibrated(
        gold,
        holdout_weeks=holdout_weeks,
        calibration_weeks=calibration_weeks,
        horizons=horizons,
        quantiles=quantiles,
        seed=seed,
        backend=backend,
    )
    metrics_frame = metrics_to_frame(metrics)
    gold_dir = Path(data_dir) / "gold"
    export_dir = Path(export_dir)
    gold_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)

    forecast_path = gold_dir / "urgencias_forecast.parquet"
    metrics_path = gold_dir / "forecast_metrics.parquet"
    comparison_path = gold_dir / "forecast_model_comparison.parquet"
    forecast_rows = write_parquet(forecast, forecast_path)
    write_parquet(metrics_frame, metrics_path)
    write_parquet(comparison, comparison_path)
    forecast_csv = export_dir / "urgencias_forecast.csv"
    metrics_csv = export_dir / "forecast_metrics.csv"
    comparison_csv = export_dir / "forecast_model_comparison.csv"
    forecast.to_csv(forecast_csv, index=False)
    metrics_frame.to_csv(metrics_csv, index=False)
    comparison.to_csv(comparison_csv, index=False)
    metrics_json_path = gold_dir / "forecast_metrics.json"
    metrics_json_path.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    summary: dict[str, Any] = {
        "backend": metrics["backend"],
        "rows": forecast_rows,
        "metrics": metrics["overall"],
        "by_horizon": metrics["by_horizon"],
        "variants": metrics["variants"],
        "paths": {
            "forecast_parquet": str(forecast_path),
            "metrics_parquet": str(metrics_path),
            "comparison_parquet": str(comparison_path),
            "forecast_csv": str(forecast_csv),
            "metrics_csv": str(metrics_csv),
            "comparison_csv": str(comparison_csv),
            "metrics_json": str(metrics_json_path),
        },
    }
    if upload:
        summary["bigquery"] = {
            "gold_resp.urgencias_forecast": load_parquet_to_table(
                forecast_path,
                project=project,
                dataset_id="gold_resp",
                table_id="urgencias_forecast",
                client=client,
                location=location,
            ),
            "gold_resp.forecast_metrics": load_parquet_to_table(
                metrics_path,
                project=project,
                dataset_id="gold_resp",
                table_id="forecast_metrics",
                client=client,
                location=location,
            ),
            "gold_resp.forecast_model_comparison": load_parquet_to_table(
                comparison_path,
                project=project,
                dataset_id="gold_resp",
                table_id="forecast_model_comparison",
                client=client,
                location=location,
            ),
        }
    return summary
