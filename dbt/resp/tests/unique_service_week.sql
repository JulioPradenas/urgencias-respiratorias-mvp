SELECT
    health_service_code,
    week_index,
    COUNT(*) AS n
FROM {{ ref('f_urgencias_semanal') }}
GROUP BY health_service_code, week_index
HAVING COUNT(*) > 1
