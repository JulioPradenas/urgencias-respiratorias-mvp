{{ config(materialized='table') }}

SELECT DISTINCT
    year,
    epi_week,
    week_index,
    week_start_date,
    EXTRACT(ISOYEAR FROM week_start_date) AS iso_year,
    EXTRACT(ISOWEEK FROM week_start_date) AS iso_week,
    CASE WHEN epi_week BETWEEN 18 AND 38 THEN TRUE ELSE FALSE END AS is_winter_season
FROM {{ ref('stg_deis_weekly') }}
