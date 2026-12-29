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
- **T5/T5b pronóstico probabilístico y calibración (`forecast.py`)**: LightGBM cuantílico P10/P50/P90/P95, horizontes 1–4 semanas, holdout 52 semanas + 52 semanas de calibración conformal. Comparación: baseline MAE 970,6 / pinball 252,3; LightGBM raw MAE 550,3 / pinball 166,3 / cobertura P10–P90 0,627; **LightGBM calibrado MAE 548,1 / pinball 160,2 / cobertura 0,728**. Salidas `urgencias_forecast` (6.032), `forecast_metrics` (5), `forecast_model_comparison` (15). Detalle en [docs/t5-forecast-results.md](docs/t5-forecast-results.md).
- **T6 alertas y escenarios (`alerts.py`, `scenarios.py`)**: alertas por razón P90/baseline estacional (verde/amarilla/naranja/roja) y escenarios de frío normal/moderado/extremo. Evaluación de alertas: recall 0,837, precisión 0,328 (global); 6.032 filas de alertas, 18.096 filas de escenarios. Detalle en [docs/t6-alerts-scenarios.md](docs/t6-alerts-scenarios.md).
- **T7 dashboard Streamlit + capa Gemini (`app.py`, `ai_service.py`, `text_to_sql.py`)**: app local en dos pestañas (`Dashboard` y `Capa IA Gemini`), con guardarraíles SQL de solo lectura y visualización de pronóstico, alertas, escenarios y comparación de modelos. Detalle en [docs/t7-ai-dashboard.md](docs/t7-ai-dashboard.md).

## Stack y estructura

- `src/resp_mvp/config.py`: `Settings` (`BIGQUERY_PROJECT`, `BIGQUERY_LOCATION`, `START_YEAR`).
- `src/resp_mvp/sources/deis.py`, `deis_download.py`: descarga WAF-aware y normalización DEIS.
- `src/resp_mvp/sources/open_meteo.py`: clima diario por región (llamada batched).
- `src/resp_mvp/ingest.py`, `aggregate.py`, `bigquery_store.py`, `cli.py`.
- `tests/`: tests offline con fixtures y mocks (sin red ni credenciales).
- `dbt/resp/`: proyecto dbt-bigquery con staging, intermediate, marts y tests.
- `src/resp_mvp/forecast.py`, `dataset.py`, `forecast_run.py`: pronóstico cuantílico, calibración, carga de gold, backtest y salidas.
- `src/resp_mvp/alerts.py`, `scenarios.py`, `alerts_run.py`: alertas y escenarios de demanda.
- `scripts/spike_validate.py`: genera reporte GO/NO-GO.
- `Makefile`: `test`, `lint`, `fetch-deis`, `ingest`, `aggregate`, `load-bigquery`, `dbt-build`, `forecast`, `alerts`, `spike`.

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
make forecast          # backtest LightGBM calibrado + comparación + carga a gold_resp
make alerts            # alertas, evaluación y escenarios de demanda + carga a gold_resp
make app               # Streamlit local en http://localhost:8502 (Dashboard + Capa IA)
make app-stop          # detener Streamlit
make spike             # regenera docs/spike-t0-t3-report.md
```

## Decisiones y límites

- No se puede crear proyecto GCP nuevo (cuota excedida): se reutiliza `csa-obra-jp` en modo Sandbox con datasets aislados `*_resp`.
- BigQuery Sandbox: 10 GiB de almacenamiento, 1 TiB/mes de consultas, expiración 60 días, sin DML.
- El detalle pesado queda en Parquet local; a BigQuery solo van agregados semanales.
- “Saturación” se aproxima como exceso sobre línea base (no hay dato público de camas); no es diagnóstico médico.
- SINCA MP2.5 e ISP virus quedan para Fase 2.

## Presentación del proyecto

Deck HTML animado (15 slides) con contexto, arquitectura, resultados, límites, traducción GCP→AWS, perfil y guion de entrevista:

- `presentation/urgencias-respiratorias-deck.standalone.html` (standalone listo para abrir/compartir)
- `presentation/README.md` (controles y estructura)

## Próximos pasos

- T8: deploy en Streamlit Community Cloud + CI y docs de portafolio.
- Mejoras T6: endurecer umbral de alerta (precisión baja) y calibrar P50–P95.
- T6: alertas y escenarios de demanda; T7: Gemini text-to-SQL + Streamlit; T8: deploy.
