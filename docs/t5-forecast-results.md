# T5 — Pronóstico probabilístico (LightGBM cuantílico)

## Configuración

- **Target:** `consultations_total_respiratory` (J00-J98) por `health_service_code` × semana epidemiológica.
- **Exclusiones:** semanas parciales (`is_partial_week = TRUE`, 2026 semanas 51 y 53).
- **Horizontes:** 1, 2, 3 y 4 semanas.
- **Cuantiles:** P10, P50, P90 y P95.
- **Backtest temporal:** últimas 52 semanas completas como holdout; entrenamiento solo con targets anteriores al corte (sin shuffle ni fuga).
- **Features sin fuga:** lags 0/1/2/4/52 del target, medias móviles 4/8, máximo 4 semanas, clima de la semana origen (temperatura mínima media, días fríos ≤5 °C, precipitación y sus medias móviles de 4 semanas), calendario de la semana objetivo (sin/cos anual, invierno), horizonte y servicio.
- **Modelo:** `LGBMRegressor(objective="quantile", alpha=q)` por cuantil, 300 árboles, seed 42; salida ordenada P10 ≤ P50 ≤ P90 ≤ P95 y recortada a ≥ 0.
- **Fallback:** línea base determinística por cuantiles históricos de las últimas 52 semanas por servicio si LightGBM no está disponible.

## Resultados del backtest real (LightGBM)

| Horizonte | Filas | MAE (P50) | Pinball loss | Cobertura P10–P90 | Cobertura P50–P95 |
|---|---:|---:|---:|---:|---:|
| 1 semana | 1.508 | 345,9 | 98,9 | 0,681 | 0,379 |
| 2 semanas | 1.508 | 472,4 | 141,5 | 0,641 | 0,355 |
| 3 semanas | 1.508 | 592,1 | 181,6 | 0,632 | 0,326 |
| 4 semanas | 1.508 | 678,2 | 207,1 | 0,641 | 0,334 |
| **Global** | **6.032** | **522,2** | **157,3** | **0,649** | **0,348** |

## Lectura honesta

- El modelo acierta el orden de magnitud y el P50 empeora de forma esperable a mayor horizonte (MAE 346 → 678).
- **La calibración de intervalos es insuficiente:** P10–P90 cubre 64,9% cuando nominalmente debería acercarse a 80%, y P50–P95 cubre 34,8%. Antes de usar alertas operativas hay que calibrar (conformal prediction o reentrenamiento de cuantiles) y comparar contra baseline.
- Conteos semanales son ruidosos y la serie 2019–2026 incluye cambios de régimen (COVID 2020–2021); esto explica parte del error.

## Salidas

- `data/gold/urgencias_forecast.parquet` (6.032 filas) → BigQuery `csa-obra-jp.gold_resp.urgencias_forecast`.
- `data/gold/forecast_metrics.parquet` (5 filas) → BigQuery `csa-obra-jp.gold_resp.forecast_metrics`.
- `exports/tableau/urgencias_forecast.csv` y `exports/tableau/forecast_metrics.csv`.
- `data/gold/forecast_metrics.json`.

## Siguiente iteración sugerida

- Calibrar intervalos por horizonte (conformal / split calibration) y validar en una temporada completa.
- Comparar contra baseline histórico y modelo por horizonte separado.
- Incorporar MP2.5 (SINCA) e ISP como features en Fase 2.
