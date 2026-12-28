"""Service layer for the optional Gemini text-to-SQL demo."""

from __future__ import annotations

from typing import Any

from resp_mvp.text_to_sql import generate_sql

GOLD_SCHEMA = "\n".join(
    [
        (
            "gold_resp.dim_health_service(health_service_code STRING, "
            "health_service_name STRING, region_code STRING, region_name STRING, "
            "establishment_count INT64)"
        ),
        (
            "gold_resp.dim_week(year INT64, epi_week INT64, week_index INT64, "
            "week_start_date DATE, iso_year INT64, iso_week INT64, "
            "is_winter_season BOOL)"
        ),
        (
            "gold_resp.f_urgencias_semanal(year INT64, epi_week INT64, "
            "week_index INT64, week_start_date DATE, health_service_code STRING, "
            "health_service_name STRING, region_code STRING, region_name STRING, "
            "consultations_total_respiratory INT64, consultations_ira_alta INT64, "
            "consultations_influenza INT64, consultations_neumonia INT64, "
            "consultations_bronquitis INT64, consultations_crisis_obstructiva INT64, "
            "consultations_otra_respiratoria INT64, consultations_covid INT64, "
            "hospitalizations_total_respiratory INT64, hospitalizations_covid INT64, "
            "reporting_establishments INT64, is_partial_week BOOL)"
        ),
        (
            "gold_resp.f_exposicion_ambiental_semanal(iso_year INT64, "
            "iso_week INT64, region_name STRING, tmin_mean_c FLOAT64, "
            "tmin_min_c FLOAT64, tmax_mean_c FLOAT64, tmean_mean_c FLOAT64, "
            "precip_total_mm FLOAT64, cold_days_le5 INT64, cold_days_le2 INT64, "
            "days INT64)"
        ),
        (
            "gold_resp.urgencias_forecast(health_service_code STRING, "
            "region_name STRING, origin_week_index INT64, target_week_index INT64, "
            "target_year INT64, target_epi_week INT64, horizon INT64, "
            "actual FLOAT64, p10 FLOAT64, p50 FLOAT64, p90 FLOAT64, p95 FLOAT64)"
        ),
        (
            "gold_resp.forecast_metrics(horizon STRING, rows INT64, mae FLOAT64, "
            "pinball_loss FLOAT64, coverage_p10_p90 FLOAT64, "
            "coverage_p50_p95 FLOAT64)"
        ),
        (
            "gold_resp.forecast_model_comparison(variant STRING, horizon STRING, "
            "rows INT64, mae FLOAT64, pinball_loss FLOAT64, "
            "coverage_p10_p90 FLOAT64, coverage_p50_p95 FLOAT64)"
        ),
        (
            "gold_resp.alertas_semanales(health_service_code STRING, "
            "health_service_name STRING, region_name STRING, "
            "origin_week_index INT64, target_week_index INT64, target_year INT64, "
            "target_epi_week INT64, horizon INT64, actual FLOAT64, p10 FLOAT64, "
            "p50 FLOAT64, p90 FLOAT64, p95 FLOAT64, baseline_expected FLOAT64, "
            "p90_baseline_ratio FLOAT64, alert_level STRING, "
            "is_excess_event BOOL, alert_positive BOOL)"
        ),
        (
            "gold_resp.alert_evaluation(horizon STRING, rows INT64, tp INT64, "
            "fp INT64, fn INT64, tn INT64, precision FLOAT64, recall FLOAT64, "
            "f1 FLOAT64, base_rate FLOAT64, alert_rate FLOAT64)"
        ),
        (
            "gold_resp.escenarios_demanda(health_service_code STRING, "
            "region_name STRING, origin_week_index INT64, target_week_index INT64, "
            "target_year INT64, target_epi_week INT64, horizon INT64, "
            "scenario STRING, uplift_factor FLOAT64, expected_p50 FLOAT64, "
            "expected_p90 FLOAT64, expected_p95 FLOAT64)"
        ),
        (
            "gold_resp.cold_response(health_service_code STRING, cold_weeks INT64, "
            "mild_weeks INT64, cold_mean_consultations FLOAT64, "
            "mild_mean_consultations FLOAT64, cold_response_ratio FLOAT64)"
        ),
    ]
)

SUGGESTED_QUESTIONS = [
    "¿Cuántos servicios de salud hay en total?",
    "¿Cuál es el total de consultas respiratorias por año?",
    "¿Qué servicio de salud tuvo más consultas respiratorias en 2025?",
    "¿Cuál es el MAE global del modelo LightGBM calibrado?",
    "¿Cuántas alertas rojas hay por horizonte?",
    "¿Cuál es la cobertura P10-P90 por horizonte del modelo calibrado?",
    "¿Qué servicios están en alerta roja en el horizonte 1?",
    "¿Qué región tiene más días fríos en promedio?",
    "¿Cuál es el escenario de frío extremo con mayor expected_p50 en horizonte 1?",
    "¿Cuál es la diferencia de MAE entre baseline y LightGBM calibrado?",
]

DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024


def answer_question(
    question: str,
    project: str,
    schema: str = GOLD_SCHEMA,
    client: Any = None,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> dict[str, Any]:
    if not project:
        raise ValueError("BigQuery project is required (BIGQUERY_PROJECT)")
    sql = generate_sql(question, schema)
    try:
        from google.cloud import bigquery
    except ImportError:
        bigquery = None
    if client is None:
        if bigquery is None:
            raise RuntimeError(
                'google-cloud-bigquery is not installed; run: pip install -e ".[bigquery]"'
            )
        client = bigquery.Client(project=project)
    if bigquery is not None:
        job_config: Any = bigquery.QueryJobConfig(
            maximum_bytes_billed=max_bytes_billed
        )
        result = client.query(sql, job_config=job_config).result()
    else:
        result = client.query(sql).result()
    rows = [dict(row) for row in result]
    bytes_processed = int(getattr(result, "total_bytes_processed", 0) or 0)
    return {
        "question": question,
        "sql": sql,
        "rows": rows,
        "row_count": len(rows),
        "bytes_processed": bytes_processed,
    }
