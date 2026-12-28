# Urgencias respiratorias Chile — MVP de pronóstico probabilístico (DEIS + Open-Meteo)

> **Estado:** T0–T3 implementados y validados con datos reales. Spike GO para Fase 1. Próximo: T4 (dbt-bigquery).

MVP de portafolio para anticipar demanda de urgencias respiratorias por Servicio de Salud y semana epidemiológica en Chile, con datos públicos y stack gratuito (BigQuery Sandbox, dbt, LightGBM cuantílico, Gemini y Streamlit).

## Hallazgos del spike T0–T3

Ver detalle en [docs/spike-t0-t3-report.md](docs/spike-t0-t3-report.md).

- **DEIS SADU** (`datos.gob.cl`, dataset `atenciones-de-urgencia-causas-respiratorias`): Parquet de 27,2 MB, actualizado 2026-12-23, **3.820.590 filas × 25 columnas**, 2014–2026. Descarga requiere WAF-aware (Playwright) → implementado en `fetch-deis`.
- Ventana 2019+ normalizada: **2.879.686 filas**, 419 semanas, **29 Servicios de Salud**, 725 establecimientos, 16 regiones. 48 filas sin establecimiento quedan en cuarentena.
- 12 causas crudas: 9 de consultas (incluye total J00-J98, 6 causas individuales y 2 COVID) y 3 de hospitalizaciones (solo total respiratorio y COVID). El total J00-J98 **no incluye COVID** (U07) y no debe sumarse junto con las causas individuales.
- Semanas parciales recientes detectadas: **2026 semanas 51 y 53**; falta semana 52. Excluir del target.
- **Open-Meteo Historical Weather** (sin API key): 16 regiones, 2019-01-01→2026-12-28, 46.704 filas diarias, 0 días faltantes; una llamada batched (sequential daba 429).
- Agregados T3: `deis_weekly_service` (140.844 filas), `weather_weekly_region` (6.688), `health_services` (29) cargados en BigQuery Sandbox `csa-obra-jp.bronze_resp` (~22,7 MB).
- **T4 dbt-bigquery (`dbt/resp`)** construido en `silver_resp` y `gold_resp`: 3 vistas staging, 2 tablas intermediate y 4 marts; `dbt build` **51 PASS / 0 ERROR**. `f_urgencias_semanal`: 12.151 filas (29 servicios × 419 semanas), `is_partial_week` marca 2026 semanas 51 y 53; 417 pares ISO año-semana con clima, 0 sin weather.
- **T5 pronóstico probabilístico (`forecast.py`)**: LightGBM cuantílico P10/P50/P90/P95, horizontes 1–4 semanas, holdout de 52 semanas. Salida `gold_resp.urgencias_forecast` (6.032 filas) y `gold_resp.forecast_metrics`; MAE global 522,2, pinball 157,3; cobertura P10–P90 0,649 (baja vs 0,80 nominal → calibrar en siguiente iteración). Detalle en [docs/t5-forecast-results.md](docs/t5-forecast-results.md).

## Stack y estructura

- `src/resp_mvp/config.py`: `Settings` (`BIGQUERY_PROJECT`, `BIGQUERY_LOCATION`, `START_YEAR`).
- `src/resp_mvp/sources/deis.py`, `deis_download.py`: descarga WAF-aware y normalización DEIS.
- `src/resp_mvp/sources/open_meteo.py`: clima diario por región (llamada batched).
- `src/resp_mvp/ingest.py`, `aggregate.py`, `bigquery_store.py`, `cli.py`.
- `tests/`: tests offline con fixtures y mocks (sin red ni credenciales).
- `dbt/resp/`: proyecto dbt-bigquery con staging, intermediate, marts y tests.
- `src/resp_mvp/forecast.py`, `dataset.py`, `forecast_run.py`: pronóstico cuantílico, carga de gold, backtest y salidas.
- `scripts/spike_validate.py`: genera reporte GO/NO-GO.
- `Makefile`: `test`, `lint`, `fetch-deis`, `ingest`, `aggregate`, `load-bigquery`, `dbt-build`, `forecast`, `spike`.

## Comandos

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev,bigquery,fetch]"
cp .env.example .env   # configurar BIGQUERY_PROJECT csa-obra-jp (Sandbox, sin billing)

make test              # pytest
make lint              # ruff
make fetch-deis        # descarga Parquet DEIS (Playwright/WAF-aware)
make ingest            # normaliza DEIS + fetch Open-Meteo
make aggregate         # agrega semanal por servicio y región
make load-bigquery     # carga bronze_resp en BigQuery Sandbox
cp dbt/resp/profiles.yml.example dbt/resp/profiles.yml
make dbt-build         # dbt build: silver_resp y gold_resp + tests
make forecast          # backtest LightGBM + carga urgencias_forecast/forecast_metrics
make spike             # regenera docs/spike-t0-t3-report.md
```

## Decisiones y límites

- No se puede crear proyecto GCP nuevo (cuota excedida): se reutiliza `csa-obra-jp` en modo Sandbox con datasets aislados `*_resp`.
- BigQuery Sandbox: 10 GiB de almacenamiento, 1 TiB/mes de consultas, expiración 60 días, sin DML.
- El detalle pesado queda en Parquet local; a BigQuery solo van agregados semanales.
- “Saturación” se aproxima como exceso sobre línea base (no hay dato público de camas); no es diagnóstico médico.
- SINCA MP2.5 e ISP virus quedan para Fase 2.

## Próximos pasos

- T5b: calibrar intervalos (conformal/split calibration) y comparar contra baseline; luego T6 alertas/escenarios, T7 Gemini + Streamlit, T8 deploy.
- T6: alertas y escenarios de demanda; T7: Gemini text-to-SQL + Streamlit; T8: deploy.
