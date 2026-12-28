{{ config(materialized='table') }}

SELECT
    health_service_code,
    health_service_name,
    region_code,
    region_name,
    establishment_count
FROM {{ ref('stg_health_services') }}
