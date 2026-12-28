# Spike T0–T3: validación de fuentes y go/no-go

Fecha: 2026-12-28T17:37:06

## Decisión

**GO para Fase 1 (MVP)** con datos DEIS + Open-Meteo. **NO-GO** para usar como target completo las semanas recientes parciales de 2026 (51, 53) ni para hospitalizaciones por causa individual (el dataset solo trae el total respiratorio y COVID hospitalizado).

## DEIS SADU — Atenciones de urgencias respiratorias

Fuente: `datos.gob.cl` dataset `atenciones-de-urgencia-causas-respiratorias` (Parquet 27,2 MB, actualizado 2026-12-23).

| Check | Resultado | Estado |
|---|---|---|
| Filas x columnas raw | 3.820.590 × 25 | OK |
| Rango años raw | 2014–2026 | OK |
| Duplicados llave (establecimiento, año, semana, causa) | 0 | OK |
| Valores negativos en NumTotal | 0 | OK |
| Filas donde suma de grupos de edad != NumTotal | 0 | OK |
| Filas sin establecimiento/región | 48 (cuarentena) | OK con exclusión |
| Filas normalizadas 2019+ | 2.879.686 | OK |
| Cuarentena | 48 filas (2026) | OK |
| Semanas epidemiológicas | 419 | OK |
| Servicios de Salud | 29 (dim: 29) | OK |
| Establecimientos | 725 | OK |
| Regiones | 16 | OK |
| Semanas por año | {2019: 52, 2020: 53, 2021: 53, 2022: 52, 2023: 52, 2024: 52, 2025: 53, 2026: 52} | Revisar 2026 |
| Semanas faltantes (2026) | [52] | Revisar cobertura |
| Semanas parciales recientes (2026) | [51, 53] | Excluir del target |

Causas crudas detectadas:

- `3`: TOTAL CAUSA SISTEMA  RESPIRATORIO (J00-J98)
- `4`: IRA Alta (J00-J06)
- `5`: Influenza (J09-J11)
- `6`: Neumonía (J12-J18)
- `7`: Bronquitis/bronquiolitis aguda (J20-J21)
- `8`: Crisis obstructiva bronquial (J40-J46)
- `9`: Otra causa respiratoria no contenidas en las categorías anteriores (J22; J30-J39, J47, J60-J98)
- `10`: TOTAL ATENCIONES POR COVID-19  Virus no Identificado U07.2
- `11`: TOTAL ATENCIONES POR COVID-19, Virus Identificado U07.1
- `33`: - Causas sistema respiratorio (J00-J98)
- `34`: - Por covid-19, virus no identificado U07.2
- `35`: - Por covid-19, virus identificado U07.1

Nota de interpretación: las causas sin prefijo `-` corresponden a atenciones de urgencia (consultas) y las que empiezan con `-` al subconjunto hospitalizado. `total_respiratory` suma las causas individuales, por lo que **no debe sumarse junto con ellas** en un mismo agregado.

## Open-Meteo Historical Weather

| Check | Resultado | Estado |
|---|---|---|
| Regiones | 16 | OK |
| Rango fechas | 2019-01-01 → 2026-12-28 | OK |
| Filas diarias | 46.704 | OK |
| Días esperados / presentes | 2919 / 2919 (faltan 0) | OK |
| Semanas ISO agregadas | 418 | OK |

Nota: se usa una sola llamada batched para 16 regiones (la API devolvió 429 con llamadas secuenciales); no requiere API key.

## Agregados T3 generados

| Tabla | Filas | Path |
|---|---:|---|
| `deis_weekly_service` | 140.844 | `data/aggregated/deis_weekly_service.parquet` |
| `weather_weekly_region` | 6.688 | `data/aggregated/weather_weekly_region.parquet` |
| `health_services` | 29 | `data/aggregated/health_services.parquet` |

Totales 2019+ (consultas, no hospitalizaciones):

- Total respiratorio (J00-J98): **33.569.228** consultas.
- Suma de causas J00-J98 (sin COVID, sin doble conteo): **33.569.278**.
- Hospitalizaciones respiratorias (total): **582.173**.

## Carga BigQuery Sandbox (`bronze_resp`)

- `csa-obra-jp.bronze_resp.deis_weekly_service`: 140.844 filas, 22.014.794 bytes
- `csa-obra-jp.bronze_resp.weather_weekly_region`: 6.688 filas, 650.826 bytes
- `csa-obra-jp.bronze_resp.health_services`: 29 filas, 1.904 bytes

## Observaciones para fijar contratos (T4)

- Target recomendado: `total_respiratory` (J00-J98 = suma de 6 causas, sin COVID) nivel Servicio de Salud × semana; COVID U07 es adicional y no está incluido en J00-J98. Causas individuales como análisis secundario.
- Duplicación de la serie: `week` 53 aparece en 2020, 2021 y 2025; no asumir 52 semanas por año. Usar `week_index` continuo para modelar.
- Excluir semanas parciales recientes y usar `week_index` continuo para series; alinear clima ISO a semana estadística DEIS en T4.
- `health_services` queda único por `health_service_code` usando la región principal por cantidad de establecimientos.
- Empezar en 2019 evita cambios de códigos previos; 2014–2018 sigue en raw por si se quiere ampliar el backtest.
- Las hospitalizaciones solo traen total respiratorio y COVID; no prometer desglose hospitalario por causa.
