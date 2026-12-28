from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DBT = ROOT / "dbt" / "resp"

REQUIRED_MODELS = [
    "models/staging/stg_deis_weekly.sql",
    "models/staging/stg_weather_weekly.sql",
    "models/staging/stg_health_services.sql",
    "models/intermediate/int_urgencias_servicio_semana.sql",
    "models/intermediate/int_semana_cobertura.sql",
    "models/marts/f_urgencias_semanal.sql",
    "models/marts/f_exposicion_ambiental_semanal.sql",
    "models/marts/dim_health_service.sql",
    "models/marts/dim_week.sql",
]


def test_dbt_project_contract():
    project = yaml.safe_load((DBT / "dbt_project.yml").read_text())
    assert project["name"] == "resp"
    assert project["profile"] == "resp"
    models = project["models"]["resp"]
    assert models["staging"]["+materialized"] == "view"
    assert models["intermediate"]["+materialized"] == "table"
    assert models["marts"]["+schema"] == "gold_resp"
    profiles = (DBT / "profiles.yml.example").read_text()
    assert "type: bigquery" in profiles
    assert "method: oauth" in profiles


def test_required_models_and_bigquery_dialect():
    for relative in REQUIRED_MODELS:
        path = DBT / relative
        assert path.exists(), relative
        sql = path.read_text().upper()
        assert "SELECT" in sql
        assert "INSERT " not in sql and "DELETE " not in sql and "UPDATE " not in sql
    assert "ISOYEAR" in (DBT / "models/marts/dim_week.sql").read_text().upper()
    assert "ROWS BETWEEN" in (
        DBT / "models/intermediate/int_semana_cobertura.sql"
    ).read_text().upper()
    assert "is_partial_week" in (
        DBT / "models/marts/f_urgencias_semanal.sql"
    ).read_text()


def test_quality_tests_declared():
    schema_files = list((DBT / "models").rglob("schema.yml"))
    assert len(schema_files) == 3
    declared = []
    for path in schema_files:
        doc = yaml.safe_load(path.read_text())
        assert doc["version"] == 2
        for model in doc.get("models", []):
            for column in model.get("columns", []):
                for test in column.get("tests", []):
                    declared.append((model["name"], column["name"], test))
    assert ("stg_deis_weekly", "health_service_code", "not_null") in declared
    assert ("f_urgencias_semanal", "consultations_total_respiratory", "not_null") in declared
    assert ("dim_health_service", "health_service_code", "unique") in declared
    assert (DBT / "tests" / "unique_service_week.sql").exists()
    assert (DBT / "tests" / "non_negative_volume.sql").exists()
