"""Load the joined gold respiratory dataset from BigQuery."""

from __future__ import annotations

from typing import Any

import pandas as pd

GOLD_QUERY = """
SELECT
    f.year,
    f.epi_week,
    f.week_index,
    f.week_start_date,
    f.health_service_code,
    f.health_service_name,
    f.region_code,
    f.region_name,
    f.consultations_total_respiratory,
    f.consultations_ira_alta,
    f.consultations_influenza,
    f.consultations_neumonia,
    f.consultations_bronquitis,
    f.consultations_crisis_obstructiva,
    f.consultations_otra_respiratoria,
    f.consultations_covid,
    f.hospitalizations_total_respiratory,
    f.hospitalizations_covid,
    f.reporting_establishments,
    f.is_partial_week,
    d.iso_year,
    d.iso_week,
    d.is_winter_season,
    w.tmin_mean_c,
    w.tmin_min_c,
    w.tmax_mean_c,
    w.tmean_mean_c,
    w.precip_total_mm,
    w.cold_days_le5,
    w.cold_days_le2
FROM `{project}.gold_resp.f_urgencias_semanal` AS f
INNER JOIN `{project}.gold_resp.dim_week` AS d
    ON f.week_index = d.week_index
LEFT JOIN `{project}.gold_resp.f_exposicion_ambiental_semanal` AS w
    ON d.iso_year = w.iso_year
    AND d.iso_week = w.iso_week
    AND f.region_name = w.region_name
ORDER BY f.health_service_code, f.week_index
"""


def load_gold_frame(project: str, client: Any = None) -> pd.DataFrame:
    if not project:
        raise ValueError("BigQuery project is required")
    if client is None:
        from google.cloud import bigquery

        client = bigquery.Client(project=project)
    query = GOLD_QUERY.format(project=project)
    return client.query(query).to_dataframe()
