"""Run T6 alert and scenario pipeline, persist outputs and load to BigQuery."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from resp_mvp.alerts import build_alerts, evaluate_alerts
from resp_mvp.bigquery_store import load_parquet_to_table
from resp_mvp.dataset import load_gold_frame
from resp_mvp.ingest import write_parquet
from resp_mvp.scenarios import build_scenarios, compute_cold_response


def run_alerts_scenarios(
    project: str | None = None,
    data_dir: Path = Path("data"),
    export_dir: Path = Path("exports") / "tableau",
    client: Any = None,
    location: str = "US",
    upload: bool = True,
) -> dict[str, Any]:
    if not project:
        raise ValueError("BIGQUERY_PROJECT or --project is required")
    forecast_path = Path(data_dir) / "gold" / "urgencias_forecast.parquet"
    if not forecast_path.exists():
        raise FileNotFoundError(
            f"forecast not found at {forecast_path}; run 'forecast' first"
        )
    forecast = pd.read_parquet(forecast_path)
    gold = load_gold_frame(project=project, client=client)
    alerts = build_alerts(forecast, gold)
    evaluation = evaluate_alerts(alerts)
    scenarios = build_scenarios(forecast, gold)
    cold_response = compute_cold_response(gold)

    gold_dir = Path(data_dir) / "gold"
    export_dir = Path(export_dir)
    gold_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "alertas_semanales": alerts,
        "alert_evaluation": evaluation,
        "escenarios_demanda": scenarios,
        "cold_response": cold_response,
    }
    paths: dict[str, str] = {}
    for name, frame in outputs.items():
        parquet_path = gold_dir / f"{name}.parquet"
        write_parquet(frame, parquet_path)
        frame.to_csv(export_dir / f"{name}.csv", index=False)
        paths[f"{name}_parquet"] = str(parquet_path)
        paths[f"{name}_csv"] = str(export_dir / f"{name}.csv")

    summary: dict[str, Any] = {
        "rows": {name: int(len(frame)) for name, frame in outputs.items()},
        "alert_levels": alerts["alert_level"].value_counts().to_dict(),
        "evaluation_overall": evaluation.iloc[0].to_dict(),
        "latest_origin_week": int(alerts["origin_week_index"].max()),
        "paths": paths,
    }
    if upload:
        summary["bigquery"] = {
            f"gold_resp.{name}": load_parquet_to_table(
                gold_dir / f"{name}.parquet",
                project=project,
                dataset_id="gold_resp",
                table_id=name,
                client=client,
                location=location,
            )
            for name in outputs
        }
    (gold_dir / "alerts_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return summary
