import pytest

from resp_mvp.config import load_settings


def test_defaults():
    settings = load_settings(environ={})
    assert settings.bigquery_project is None
    assert settings.bigquery_location == "US"
    assert settings.start_year == 2019


def test_rejects_out_of_range_start_year():
    with pytest.raises(ValueError):
        load_settings(environ={"START_YEAR": "2000"})
    with pytest.raises(ValueError):
        load_settings(environ={"START_YEAR": "2031"})


def test_reads_env_values():
    settings = load_settings(
        environ={
            "BIGQUERY_PROJECT": "proj",
            "BIGQUERY_LOCATION": "US",
            "START_YEAR": "2020",
        }
    )
    assert settings.bigquery_project == "proj"
    assert settings.start_year == 2020
