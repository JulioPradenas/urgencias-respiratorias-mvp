{{ config(materialized='table') }}

WITH weekly AS (
    SELECT
        year,
        epi_week,
        week_index,
        SUM(consultations_total_respiratory) AS consultations_total_respiratory,
        SUM(reporting_establishments) AS reporting_establishments
    FROM {{ ref('int_urgencias_servicio_semana') }}
    GROUP BY year, epi_week, week_index
),

with_trailing AS (
    SELECT
        year,
        epi_week,
        week_index,
        consultations_total_respiratory,
        reporting_establishments,
        AVG(consultations_total_respiratory) OVER (
            ORDER BY week_index
            ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING
        ) AS trailing_4w_avg_consultations,
        MAX(epi_week) OVER (PARTITION BY year) AS max_epi_week_year,
        MAX(year) OVER () AS max_year
    FROM weekly
)

SELECT
    year,
    epi_week,
    week_index,
    consultations_total_respiratory,
    reporting_establishments,
    trailing_4w_avg_consultations,
    (
        year = max_year
        AND epi_week >= max_epi_week_year - 3
        AND consultations_total_respiratory < 0.5 * trailing_4w_avg_consultations
    ) AS is_partial_week
FROM with_trailing
