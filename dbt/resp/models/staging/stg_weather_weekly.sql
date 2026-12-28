{{ config(materialized='view') }}

SELECT
    CAST(iso_year AS INT64) AS iso_year,
    CAST(iso_week AS INT64) AS iso_week,
    CAST(region_name AS STRING) AS region_name,
    CAST(tmin_mean_c AS FLOAT64) AS tmin_mean_c,
    CAST(tmin_min_c AS FLOAT64) AS tmin_min_c,
    CAST(tmax_mean_c AS FLOAT64) AS tmax_mean_c,
    CAST(tmean_mean_c AS FLOAT64) AS tmean_mean_c,
    CAST(precip_total_mm AS FLOAT64) AS precip_total_mm,
    CAST(cold_days_le5 AS INT64) AS cold_days_le5,
    CAST(cold_days_le2 AS INT64) AS cold_days_le2,
    CAST(days AS INT64) AS days
FROM {{ source('bronze_resp', 'weather_weekly_region') }}
WHERE iso_year IS NOT NULL
  AND iso_week IS NOT NULL
  AND region_name IS NOT NULL
