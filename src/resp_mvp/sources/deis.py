"""DEIS SADU respiratory emergency weekly dataset normalization."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

RAW_COLUMN_MAP = {
    "EstablecimientoCodigo": "establishment_code",
    "EstablecimientoGlosa": "establishment_name",
    "RegionCodigo": "region_code",
    "RegionGlosa": "region_name",
    "ComunaCodigo": "comuna_code",
    "ComunaGlosa": "comuna_name",
    "ServicioSaludCodigo": "health_service_code",
    "ServicioSaludGlosa": "health_service_name",
    "TipoEstablecimiento": "establishment_type",
    "DependenciaAdministrativa": "admin_dependency",
    "NivelAtencion": "care_level",
    "TipoUrgencia": "urgency_type",
    "Latitud": "latitude",
    "Longitud": "longitude",
    "NivelComplejidad": "complexity_level",
    "Anio": "year",
    "SemanaEstadistica": "epi_week",
    "OrdenCausa": "cause_order",
    "Causa": "cause",
    "NumTotal": "total",
    "NumMenor1Anio": "age_under_1",
    "Num1a4Anios": "age_1_4",
    "Num5a14Anios": "age_5_14",
    "Num15a64Anios": "age_15_64",
    "Num65oMas": "age_65_plus",
}

CAUSE_LABELS_ES = {
    "total_respiratory": "Total respiratorio (J00-J98)",
    "ira_alta": "IRA alta (J00-J06)",
    "influenza": "Influenza (J09-J11)",
    "neumonia": "Neumonía (J12-J18)",
    "bronquitis": "Bronquitis/bronquiolitis (J20-J21)",
    "crisis_obstructiva": "Crisis obstructiva bronquial (J40-J46)",
    "otra_respiratoria": "Otra causa respiratoria",
    "covid_identified": "COVID-19 virus identificado",
    "covid_unidentified": "COVID-19 virus no identificado",
}

AGE_COLUMNS = ["age_under_1", "age_1_4", "age_5_14", "age_15_64", "age_65_plus"]


def _ascii_fold(text: str) -> str:
    replacements = {
        "á": "a",
        "é": "e",
        "í": "i",
        "ó": "o",
        "ú": "u",
        "ü": "u",
        "ñ": "n",
    }
    normalized = " ".join(text.strip().lower().split())
    return "".join(replacements.get(char, char) for char in normalized)


def classify_cause(cause: str) -> tuple[str, str]:
    """Return (row_kind, cause_key) from the raw DEIS cause label."""
    text = " ".join(str(cause).split()).strip()
    row_kind = "consultations"
    if text.startswith("-"):
        row_kind = "hospitalizations"
        text = text[1:].strip()
    folded = _ascii_fold(text)
    key = None
    if folded.startswith("total causa sistema respiratorio") or folded.startswith(
        "causas sistema respiratorio"
    ):
        key = "total_respiratory"
    elif folded.startswith("ira alta"):
        key = "ira_alta"
    elif folded.startswith("influenza"):
        key = "influenza"
    elif folded.startswith("neumonia"):
        key = "neumonia"
    elif folded.startswith("bronquitis"):
        key = "bronquitis"
    elif folded.startswith("crisis obstructiva"):
        key = "crisis_obstructiva"
    elif folded.startswith("otra causa respiratoria"):
        key = "otra_respiratoria"
    elif "covid-19" in folded and "no identificado" in folded:
        key = "covid_unidentified"
    elif "covid-19" in folded and "identificado" in folded:
        key = "covid_identified"
    if key is None:
        raise ValueError(f"unmapped DEIS cause: {cause!r}")
    return row_kind, key


def _week_start(year: int, week: int) -> date:
    try:
        return date.fromisocalendar(year, week, 1)
    except ValueError:
        # Chile's statistical week 53 can overflow ISO weeks; use last ISO Monday.
        return date.fromisocalendar(year + 1, 1, 1) - timedelta(days=7)


def normalize_deis(
    df: pd.DataFrame, start_year: int = 2019
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Normalize DEIS raw data and split invalid rows into quarantine."""
    missing = sorted(set(RAW_COLUMN_MAP) - set(df.columns))
    if missing:
        raise ValueError(f"missing DEIS columns: {missing}")
    data = df.rename(columns=RAW_COLUMN_MAP).copy()
    data["cause"] = data["cause"].astype(str)
    classified = data["cause"].map(classify_cause)
    data["row_kind"] = [item[0] for item in classified]
    data["cause_key"] = [item[1] for item in classified]

    data["year"] = pd.to_numeric(data["year"], errors="coerce").astype("Int64")
    data["epi_week"] = pd.to_numeric(data["epi_week"], errors="coerce").astype("Int64")
    numeric_cols = ["total", *AGE_COLUMNS]
    for column in numeric_cols:
        data[column] = pd.to_numeric(data[column], errors="coerce").fillna(0).astype("int64")
    data = data[data["year"].notna() & data["epi_week"].notna()]
    data["year"] = data["year"].astype("int64")
    data["epi_week"] = data["epi_week"].astype("int64")
    data = data[data["year"] >= start_year].copy()

    key_cols = ["establishment_code", "health_service_code", "region_name"]
    missing_key = data[key_cols].isna().any(axis=1)
    quarantine = data[missing_key].copy()
    clean = data[~missing_key].copy()

    week_pairs = (
        clean[["year", "epi_week"]]
        .drop_duplicates()
        .sort_values(["year", "epi_week"])
        .reset_index(drop=True)
    )
    week_pairs["week_index"] = range(1, len(week_pairs) + 1)
    week_starts = [
        _week_start(int(year), int(week))
        for year, week in week_pairs[["year", "epi_week"]].itertuples(index=False)
    ]
    week_pairs["week_start_date"] = week_starts
    clean = clean.merge(week_pairs, on=["year", "epi_week"], how="left")
    clean["week_start_date"] = pd.to_datetime(clean["week_start_date"])

    for column in ["establishment_code", "health_service_code", "region_code", "comuna_code"]:
        clean[column] = clean[column].astype(str)
    clean = clean.sort_values(
        ["year", "epi_week", "health_service_code", "row_kind", "cause_key", "establishment_code"]
    ).reset_index(drop=True)
    summary = {
        "raw_rows": len(df),
        "kept_rows": len(clean),
        "quarantine_rows": len(quarantine),
        "weeks": len(week_pairs),
        "services": int(clean["health_service_code"].nunique()),
        "establishments": int(clean["establishment_code"].nunique()),
        "min_year": int(clean["year"].min()) if len(clean) else 0,
        "max_year": int(clean["year"].max()) if len(clean) else 0,
    }
    return clean, quarantine, summary


def build_services_dim(clean: pd.DataFrame) -> pd.DataFrame:
    """One row per health_service_code using its primary region by establishment count."""
    grouped = (
        clean.groupby(
            [
                "health_service_code",
                "health_service_name",
                "region_code",
                "region_name",
            ],
            as_index=False,
        )
        .agg(establishment_count=("establishment_code", "nunique"))
        .sort_values(
            ["health_service_code", "establishment_count", "region_code"],
            ascending=[True, False, True],
        )
    )
    primary = grouped.drop_duplicates("health_service_code", keep="first")
    primary = primary.sort_values(["region_code", "health_service_code"]).reset_index(
        drop=True
    )
    return primary[
        [
            "health_service_code",
            "health_service_name",
            "region_code",
            "region_name",
            "establishment_count",
        ]
    ]
