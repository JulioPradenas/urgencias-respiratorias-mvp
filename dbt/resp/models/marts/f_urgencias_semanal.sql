{{ config(materialized='table') }}

SELECT
    u.year,
    u.epi_week,
    u.week_index,
    u.week_start_date,
    u.health_service_code,
    u.health_service_name,
    u.region_code,
    u.region_name,
    u.consultations_total_respiratory,
    u.consultations_ira_alta,
    u.consultations_influenza,
    u.consultations_neumonia,
    u.consultations_bronquitis,
    u.consultations_crisis_obstructiva,
    u.consultations_otra_respiratoria,
    u.consultations_covid,
    u.hospitalizations_total_respiratory,
    u.hospitalizations_covid,
    u.reporting_establishments,
    COALESCE(c.is_partial_week, FALSE) AS is_partial_week
FROM {{ ref('int_urgencias_servicio_semana') }} AS u
LEFT JOIN {{ ref('int_semana_cobertura') }} AS c
    ON u.year = c.year
    AND u.epi_week = c.epi_week
    AND u.week_index = c.week_index
