{{ config(materialized='table') }}

WITH base AS (
    SELECT
        year,
        epi_week,
        week_index,
        week_start_date,
        health_service_code,
        health_service_name,
        row_kind,
        cause_key,
        total,
        establishment_count
    FROM {{ ref('stg_deis_weekly') }}
),

pivoted AS (
    SELECT
        year,
        epi_week,
        week_index,
        week_start_date,
        health_service_code,
        health_service_name,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'total_respiratory' THEN total ELSE 0 END) AS consultations_total_respiratory,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'ira_alta' THEN total ELSE 0 END) AS consultations_ira_alta,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'influenza' THEN total ELSE 0 END) AS consultations_influenza,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'neumonia' THEN total ELSE 0 END) AS consultations_neumonia,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'bronquitis' THEN total ELSE 0 END) AS consultations_bronquitis,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'crisis_obstructiva' THEN total ELSE 0 END) AS consultations_crisis_obstructiva,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key = 'otra_respiratoria' THEN total ELSE 0 END) AS consultations_otra_respiratoria,
        SUM(CASE WHEN row_kind = 'consultations' AND cause_key IN ('covid_identified', 'covid_unidentified') THEN total ELSE 0 END) AS consultations_covid,
        SUM(CASE WHEN row_kind = 'hospitalizations' AND cause_key = 'total_respiratory' THEN total ELSE 0 END) AS hospitalizations_total_respiratory,
        SUM(CASE WHEN row_kind = 'hospitalizations' AND cause_key IN ('covid_identified', 'covid_unidentified') THEN total ELSE 0 END) AS hospitalizations_covid,
        MAX(establishment_count) AS reporting_establishments
    FROM base
    GROUP BY
        year,
        epi_week,
        week_index,
        week_start_date,
        health_service_code,
        health_service_name
)

SELECT
    p.*,
    s.region_code,
    s.region_name
FROM pivoted AS p
LEFT JOIN {{ ref('stg_health_services') }} AS s
    ON p.health_service_code = s.health_service_code
