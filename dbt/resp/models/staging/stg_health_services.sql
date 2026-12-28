{{ config(materialized='view') }}

SELECT
    CAST(health_service_code AS STRING) AS health_service_code,
    CAST(health_service_name AS STRING) AS health_service_name,
    CAST(region_code AS STRING) AS region_code,
    CAST(region_name AS STRING) AS region_name,
    CAST(establishment_count AS INT64) AS establishment_count
FROM {{ source('bronze_resp', 'health_services') }}
WHERE health_service_code IS NOT NULL
