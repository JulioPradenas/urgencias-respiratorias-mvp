{{ config(materialized='table') }}

SELECT
    iso_year,
    iso_week,
    region_name,
    tmin_mean_c,
    tmin_min_c,
    tmax_mean_c,
    tmean_mean_c,
    precip_total_mm,
    cold_days_le5,
    cold_days_le2,
    days
FROM {{ ref('stg_weather_weekly') }}
