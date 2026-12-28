# T5 — Pronóstico probabilístico (LightGBM cuantílico) + T5b calibración

## Configuración

- **Target:** `consultations_total_respiratory` (J00-J98) por `health_service_code` × semana epidemiológica.
- **Exclusiones:** `is_partial_week = TRUE` (2026 semanas 51 y 53).
- **Horizontes:** 1–4 semanas. **Cuantiles:** P10, P50, P90, P95.
- **Backtest temporal:** últimas 52 semanas completas como test; 52 semanas previas como calibración (conformal split); entrenamiento LightGBM con lo anterior (sin fuga ni shuffle).
- **Calibración T5b:** ajuste conformal aditivo por horizonte y cuantil usando residuos fuera de muestra de la ventana de calibración; predicciones ordenadas P10 ≤ P50 ≤ P90 ≤ P95 y recortadas a ≥ 0.
- **Comparación:** baseline histórico (cuantiles de las últimas 52 semanas por servicio) vs LightGBM raw vs LightGBM calibrado.
- **Fallback:** baseline determinístico si LightGBM no está instalado.

## Comparación global (6.032 filas)

| Variante | MAE (P50) | Pinball loss | Cobertura P10–P90 | Cobertura P50–P95 |
|---|---:|---:|---:|---:|
| Baseline | 970,6 | 252,3 | 0,826 | 0,342 |
| LightGBM raw | 550,3 | 166,3 | 0,627 | 0,321 |
| **LightGBM calibrado** | **548,1** | **160,2** | **0,728** | **0,397** |

## LightGBM calibrado por horizonte

| Horizonte | Filas | MAE (P50) | Pinball loss | Cobertura P10–P90 | Cobertura P50–P95 |
|---|---:|---:|---:|---:|---:|
| 1 semana | 1.508 | 363,8 | 104,6 | 0,726 | 0,377 |
| 2 semanas | 1.508 | 492,7 | 146,0 | 0,723 | 0,397 |
| 3 semanas | 1.508 | 623,5 | 182,2 | 0,727 | 0,404 |
| 4 semanas | 1.508 | 712,3 | 208,0 | 0,737 | 0,410 |
| **Global** | **6.032** | **548,1** | **160,2** | **0,728** | **0,397** |

## Lectura honesta

- LightGBM calibrado reduce MAE ~44% y pinball ~36% frente al baseline.
- La calibración conformal lleva la cobertura P10–P90 de 0,627 a 0,728 (más cerca del 0,80 nominal, aún conservadora); P50–P95 queda en 0,397 (esperado ~0,45 si estuviera perfectamente calibrado).
- El error crece de forma esperable con el horizonte (MAE 364 → 712).
- Queda pendiente calibrar por temporada/región o usar CQR completo antes de alertas operativas.

## Salidas

- `data/gold/urgencias_forecast.parquet` (6.032 filas) → BigQuery `csa-obra-jp.gold_resp.urgencias_forecast`.
- `data/gold/forecast_metrics.parquet` (5 filas) → `gold_resp.forecast_metrics`.
- `data/gold/forecast_model_comparison.parquet` (15 filas) → `gold_resp.forecast_model_comparison`.
- CSVs equivalentes en `exports/tableau/`.
