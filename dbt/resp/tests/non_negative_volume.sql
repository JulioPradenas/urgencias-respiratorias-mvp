SELECT *
FROM {{ ref('f_urgencias_semanal') }}
WHERE consultations_total_respiratory < 0
   OR consultations_ira_alta < 0
   OR hospitalizations_total_respiratory < 0
   OR reporting_establishments < 0
