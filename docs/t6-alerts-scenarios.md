# T6 — Alertas y escenarios de demanda

## Alertas (`gold_resp.alertas_semanales`)

- **Baseline estacional:** mediana de `consultations_total_respiratory` del mismo Servicio de Salud y semana epidemiológica en años anteriores al año objetivo (sin usar datos del año objetivo).
- **Regla de alerta:** razón `P90 / baseline_estacional`:
  - `verde` < 1,15
  - `amarilla` ≥ 1,15
  - `naranja` ≥ 1,30
  - `roja` ≥ 1,50
- **Evento de exceso evaluado:** `actual >= 1,3 × baseline`.
- **Alerta positiva:** nivel `naranja` o `roja`.

### Evaluación sobre holdout T5 (6.032 filas)

| Horizonte | Filas | Precisión | Recall | F1 | Tasa base (evento) | Tasa de alerta |
|---|---:|---:|---:|---:|---:|---:|
| Global | 6.032 | 0,328 | 0,837 | 0,472 | 0,203 | 0,517 |
| 1 semana | 1.508 | 0,459 | 0,869 | 0,601 | 0,203 | 0,385 |
| 2 semanas | 1.508 | 0,349 | 0,840 | 0,493 | 0,203 | 0,488 |
| 3 semanas | 1.508 | 0,292 | 0,814 | 0,430 | 0,203 | 0,565 |
| 4 semanas | 1.508 | 0,265 | 0,824 | 0,401 | 0,203 | 0,631 |

**Lectura:** la regla captura ~82–87% de los eventos de exceso (buen recall) pero emite demasiadas alertas (precisión 0,27–0,46). Sirve como capa de priorización y debe endurecerse (umbral más alto, doble condición P90+P95, o validación por temporada) antes de uso operativo.

### Distribución de niveles (6.032 filas)
- Roja: 1.886 · Naranja: 1.233 · Amarilla: 1.186 · Verde: 1.727.
- Último origen disponible (`origin_week_index = 416`): 29 filas (horizonte 1), con 5 rojas, 11 naranjas, 7 amarillas y 6 verdes.

## Escenarios de frío (`gold_resp.escenarios_demanda`)

- **Respuesta observacional al frío:** por Servicio de Salud, en semanas de invierno (18–38) se compara el promedio de consultas en semanas frías (`cold_days_le5 >= 4`) vs semanas suaves (`<= 1`); razón recortada a [1,0; 2,5].
- Razones observadas: mediana 1,09, p75 1,18, máximo 1,29 (29 servicios).
- Escenarios aplicados al pronóstico calibrado:
  - `normal`: factor 1,0.
  - `frio_moderado`: `1 + 0,5 × (razón − 1)`.
  - `frio_extremo`: razón completa.
- 18.096 filas = 6.032 pronósticos × 3 escenarios.
- **No es causal:** es una sensibilidad observacional de escenario.

## Salidas y BigQuery

- `gold_resp.alertas_semanales` (6.032), `gold_resp.alert_evaluation` (5), `gold_resp.escenarios_demanda` (18.096), `gold_resp.cold_response` (29).
- Parquet en `data/gold/` y CSV en `exports/tableau/` (`alertas_semanales.csv`, `alert_evaluation.csv`, `escenarios_demanda.csv`, `cold_response.csv`).
- `make alerts` reproduce todo el pipeline T6.
