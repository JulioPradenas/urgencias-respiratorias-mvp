{{ config(materialized='view') }}

SELECT
    CAST(year AS INT64) AS year,
    CAST(epi_week AS INT64) AS epi_week,
    CAST(week_index AS INT64) AS week_index,
    CAST(week_start_date AS DATE) AS week_start_date,
    CAST(health_service_code AS STRING) AS health_service_code,
    CAST(health_service_name AS STRING) AS health_service_name,
    CAST(row_kind AS STRING) AS row_kind,
    CAST(cause_key AS STRING) AS cause_key,
    CAST(total AS INT64) AS total,
    CAST(age_under_1 AS INT64) AS age_under_1,
    CAST(age_1_4 AS INT64) AS age_1_4,
    CAST(age_5_14 AS INT64) AS age_5_14,
    CAST(age_15_64 AS INT64) AS age_15_64,
    CAST(age_65_plus AS INT64) AS age_65_plus,
    CAST(establishment_count AS INT64) AS establishment_count
FROM {{ source('bronze_resp', 'deis_weekly_service') }}
WHERE year IS NOT NULL
  AND epi_week IS NOT NULL
  AND health_service_code IS NOT NULL
