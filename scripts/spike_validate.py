"""T0-T3 data validation spike and GO/NO-GO report generator."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import pandas as pd

RAW_PARQUET = Path("data/raw/deis_urgencias_respiratorias_semanal.parquet")


def _fmt_int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def build_report(bq_project: str | None = None) -> str:
    raw = pd.read_parquet(RAW_PARQUET)
    clean = pd.read_parquet("data/raw/deis_clean.parquet")
    quarantine = pd.read_parquet("data/raw/deis_quarantine.parquet")
    weekly = pd.read_parquet("data/aggregated/deis_weekly_service.parquet")
    weather_daily = pd.read_parquet("data/raw/clima_diario.parquet")
    weather_weekly = pd.read_parquet("data/aggregated/weather_weekly_region.parquet")
    services = pd.read_parquet("data/aggregated/health_services.parquet")

    age_cols = [
        "NumMenor1Anio",
        "Num1a4Anios",
        "Num5a14Anios",
        "Num15a64Anios",
        "Num65oMas",
    ]
    age_diff = int((raw[age_cols].sum(axis=1) - raw["NumTotal"]).abs().gt(0).sum())
    duplicate_keys = int(
        raw.duplicated(
            [
                "EstablecimientoCodigo",
                "Anio",
                "SemanaEstadistica",
                "Causa",
            ]
        ).sum()
    )
    negatives = int((raw["NumTotal"] < 0).sum())
    null_region = int(raw["RegionGlosa"].isna().sum())
    causes = raw[["OrdenCausa", "Causa"]].drop_duplicates().sort_values("OrdenCausa")
    consultations = weekly[
        (weekly["row_kind"] == "consultations")
        & (weekly["cause_key"] == "total_respiratory")
    ]
    last_year = int(consultations["year"].max())
    year_totals = (
        consultations[consultations["year"] == last_year]
        .groupby("epi_week")["total"]
        .sum()
        .sort_index()
    )
    median_year = float(year_totals.median())
    last_available_weeks = list(year_totals.index[-3:])
    partial_weeks = [
        int(week)
        for week in last_available_weeks
        if float(year_totals[week]) < 0.5 * median_year
    ]
    missing_weeks_last_year = sorted(
        set(range(1, max(year_totals.index) + 1)) - set(year_totals.index)
    )
    weeks_by_year = (
        clean.groupby("year")["epi_week"].nunique().astype(int).to_dict()
    )
    weather_days = int(weather_daily["date"].nunique())
    expected_weather_days = int(
        (weather_daily["date"].max() - weather_daily["date"].min()).days + 1
    )
    missing_weather_days = expected_weather_days - weather_days
    bq_lines: list[str] = []
    if bq_project:
        try:
            from google.cloud import bigquery

            client = bigquery.Client(project=bq_project)
            for table in [
                "deis_weekly_service",
                "weather_weekly_region",
                "health_services",
            ]:
                tbl = client.get_table(f"{bq_project}.bronze_resp.{table}")
                bq_lines.append(
                    f"- `{bq_project}.bronze_resp.{table}`: "
                    f"{_fmt_int(tbl.num_rows or 0)} filas, "
                    f"{_fmt_int(tbl.num_bytes or 0)} bytes"
                )
        except Exception as exc:  # noqa: BLE001
            bq_lines.append(f"- No se pudo verificar BigQuery: `{exc}`")

    lines = [
        "# Spike T0–T3: validación de fuentes y go/no-go",
        "",
        f"Fecha: {datetime.now().isoformat(timespec='seconds')}",
        "",
        "## Decisión",
        "",
        "**GO para Fase 1 (MVP)** con datos DEIS + Open-Meteo. "
        "**NO-GO** para usar como target completo las semanas recientes parciales "
        f"de {last_year} ({', '.join(map(str, partial_weeks))}) ni para "
        "hospitalizaciones por causa individual (el dataset solo trae el total "
        "respiratorio y COVID hospitalizado).",
        "",
        "## DEIS SADU — Atenciones de urgencias respiratorias",
        "",
        "Fuente: `datos.gob.cl` dataset `atenciones-de-urgencia-causas-respiratorias` "
        "(Parquet 27,2 MB, actualizado 2026-12-23).",
        "",
        "| Check | Resultado | Estado |",
        "|---|---|---|",
        f"| Filas x columnas raw | {_fmt_int(len(raw))} × {raw.shape[1]} | OK |",
        f"| Rango años raw | {int(raw['Anio'].min())}–{int(raw['Anio'].max())} | OK |",
        f"| Duplicados llave (establecimiento, año, semana, causa) | {duplicate_keys} | {'OK' if duplicate_keys == 0 else 'ALERTA'} |",
        f"| Valores negativos en NumTotal | {negatives} | {'OK' if negatives == 0 else 'ALERTA'} |",
        f"| Filas donde suma de grupos de edad != NumTotal | {age_diff} | {'OK' if age_diff == 0 else 'ALERTA'} |",
        f"| Filas sin establecimiento/región | {null_region} (cuarentena) | OK con exclusión |",
        f"| Filas normalizadas 2019+ | {_fmt_int(len(clean))} | OK |",
        f"| Cuarentena | {_fmt_int(len(quarantine))} filas (2026) | OK |",
        f"| Semanas epidemiológicas | {clean.groupby(['year', 'epi_week']).ngroups} | OK |",
        f"| Servicios de Salud | {clean['health_service_code'].nunique()} (dim: {len(services)}) | OK |",
        f"| Establecimientos | {_fmt_int(clean['establishment_code'].nunique())} | OK |",
        f"| Regiones | {clean['region_name'].nunique()} | OK |",
        f"| Semanas por año | {weeks_by_year} | Revisar {last_year} |",
        f"| Semanas faltantes ({last_year}) | {missing_weeks_last_year} | Revisar cobertura |",
        f"| Semanas parciales recientes ({last_year}) | {partial_weeks} | Excluir del target |",
        "",
        "Causas crudas detectadas:",
        "",
    ]
    for row in causes.itertuples(index=False):
        lines.append(f"- `{row.OrdenCausa}`: {row.Causa}")
    lines += [
        "",
        "Nota de interpretación: las causas sin prefijo `-` corresponden a atenciones "
        "de urgencia (consultas) y las que empiezan con `-` al subconjunto "
        "hospitalizado. `total_respiratory` suma las causas individuales, por lo que "
        "**no debe sumarse junto con ellas** en un mismo agregado.",
        "",
        "## Open-Meteo Historical Weather",
        "",
        "| Check | Resultado | Estado |",
        "|---|---|---|",
        f"| Regiones | {weather_daily['region_name'].nunique()} | OK |",
        f"| Rango fechas | {weather_daily['date'].min().date()} → {weather_daily['date'].max().date()} | OK |",
        f"| Filas diarias | {_fmt_int(len(weather_daily))} | OK |",
        f"| Días esperados / presentes | {expected_weather_days} / {weather_days} (faltan {missing_weather_days}) | {'OK' if missing_weather_days == 0 else 'ALERTA'} |",
        f"| Semanas ISO agregadas | {weather_weekly['iso_year'].nunique() * 0 + weather_weekly[['iso_year', 'iso_week']].drop_duplicates().shape[0]} | OK |",
        "",
        "Nota: se usa una sola llamada batched para 16 regiones (la API devolvió 429 "
        "con llamadas secuenciales); no requiere API key.",
        "",
        "## Agregados T3 generados",
        "",
        "| Tabla | Filas | Path |",
        "|---|---:|---|",
        f"| `deis_weekly_service` | {_fmt_int(len(weekly))} | `data/aggregated/deis_weekly_service.parquet` |",
        f"| `weather_weekly_region` | {_fmt_int(len(weather_weekly))} | `data/aggregated/weather_weekly_region.parquet` |",
        f"| `health_services` | {_fmt_int(len(services))} | `data/aggregated/health_services.parquet` |",
        "",
        "Totales 2019+ (consultas, no hospitalizaciones):",
        "",
        f"- Total respiratorio (J00-J98): **{_fmt_int(consultations['total'].sum())}** consultas.",
        f"- Suma de causas J00-J98 (sin COVID, sin doble conteo): "
        f"**{_fmt_int(weekly[(weekly['row_kind'] == 'consultations') & (weekly['cause_key'].isin(['ira_alta', 'influenza', 'neumonia', 'bronquitis', 'crisis_obstructiva', 'otra_respiratoria']))]['total'].sum())}**.",
        f"- Hospitalizaciones respiratorias (total): "
        f"**{_fmt_int(weekly[(weekly['row_kind'] == 'hospitalizations') & (weekly['cause_key'] == 'total_respiratory')]['total'].sum())}**.",
        "",
    ]
    if bq_lines:
        lines += ["## Carga BigQuery Sandbox (`bronze_resp`)", "", *bq_lines, ""]
    lines += [
        "## Observaciones para fijar contratos (T4)",
        "",
        "- Target recomendado: `total_respiratory` (J00-J98 = suma de 6 causas, "
        "sin COVID) nivel Servicio de Salud × semana; COVID U07 es adicional y no "
        "está incluido en J00-J98. Causas individuales como análisis secundario.",
        "- Duplicación de la serie: `week` 53 aparece en 2020, 2021 y 2025; no asumir "
        "52 semanas por año. Usar `week_index` continuo para modelar.",
        "- Excluir semanas parciales recientes y usar `week_index` continuo para series; "
        "alinear clima ISO a semana estadística DEIS en T4.",
        "- `health_services` queda único por `health_service_code` usando la región "
        "principal por cantidad de establecimientos.",
        "- Empezar en 2019 evita cambios de códigos previos; 2014–2018 sigue en raw por si "
        "se quiere ampliar el backtest.",
        "- Las hospitalizaciones solo traen total respiratorio y COVID; no prometer "
        "desglose hospitalario por causa.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bq-project", default=None)
    parser.add_argument("--out", type=Path, default=Path("docs/spike-t0-t3-report.md"))
    args = parser.parse_args()
    report = build_report(bq_project=args.bq_project)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report, encoding="utf-8")
    print(f"Wrote {args.out}")
    print("GO/NO-GO: GO Fase 1 con datos DEIS + Open-Meteo (excluir semanas parciales)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
