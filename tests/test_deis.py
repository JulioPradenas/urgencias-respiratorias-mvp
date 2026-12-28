import pandas as pd
import pytest

from resp_mvp.sources.deis import RAW_COLUMN_MAP, classify_cause, normalize_deis


def _raw_row(**overrides):
    base = {column: None for column in RAW_COLUMN_MAP}
    base.update(
        {
            "EstablecimientoCodigo": "201063",
            "EstablecimientoGlosa": "SAPU TEST",
            "RegionCodigo": "13",
            "RegionGlosa": "Metropolitana de Santiago",
            "ComunaCodigo": "13108",
            "ComunaGlosa": "Independencia",
            "ServicioSaludCodigo": "9",
            "ServicioSaludGlosa": "Servicio de Salud Metropolitano Norte",
            "TipoEstablecimiento": "SAPU",
            "DependenciaAdministrativa": "Municipal",
            "NivelAtencion": "Primer Nivel",
            "TipoUrgencia": "Urgencia Ambulatoria (SAPU)",
            "NivelComplejidad": "Baja Complejidad",
            "Anio": 2025,
            "SemanaEstadistica": 29,
            "OrdenCausa": 3,
            "Causa": "TOTAL CAUSA SISTEMA  RESPIRATORIO (J00-J98)",
            "NumTotal": 295,
            "NumMenor1Anio": 23,
            "Num1a4Anios": 54,
            "Num5a14Anios": 46,
            "Num15a64Anios": 156,
            "Num65oMas": 16,
        }
    )
    base.update(overrides)
    return base


def test_classify_cause_consultations_and_hospitalizations():
    assert classify_cause("TOTAL CAUSA SISTEMA  RESPIRATORIO (J00-J98)") == (
        "consultations",
        "total_respiratory",
    )
    assert classify_cause("IRA Alta (J00-J06)") == ("consultations", "ira_alta")
    assert classify_cause("- Causas sistema respiratorio (J00-J98)") == (
        "hospitalizations",
        "total_respiratory",
    )
    assert classify_cause("- Por covid-19, virus identificado U07.1") == (
        "hospitalizations",
        "covid_identified",
    )
    with pytest.raises(ValueError):
        classify_cause("Causa desconocida")


def test_normalize_deis_maps_columns_and_filters():
    rows = [
        _raw_row(),
        _raw_row(
            Anio=2024,
            SemanaEstadistica=5,
            Causa="IRA Alta (J00-J06)",
            NumTotal=22,
            NumMenor1Anio=0,
            Num1a4Anios=1,
            Num5a14Anios=1,
            Num15a64Anios=20,
            Num65oMas=0,
        ),
        _raw_row(
            EstablecimientoCodigo=None,
            EstablecimientoGlosa=None,
            RegionCodigo=None,
            RegionGlosa=None,
            ServicioSaludCodigo=None,
            ServicioSaludGlosa=None,
        ),
        _raw_row(Anio=2015),
    ]
    df = pd.DataFrame(rows)

    clean, quarantine, summary = normalize_deis(df, start_year=2019)

    assert len(clean) == 2
    assert len(quarantine) == 1
    assert summary["quarantine_rows"] == 1
    assert summary["weeks"] == 2
    assert list(clean["week_index"].unique()) == [1, 2]
    assert clean.loc[clean["year"] == 2025, "cause_key"].iloc[0] == "total_respiratory"
    assert clean.loc[clean["year"] == 2024, "cause_key"].iloc[0] == "ira_alta"
    assert clean.loc[clean["year"] == 2025, "week_start_date"].iloc[0] == pd.Timestamp(
        "2025-07-14"
    )
