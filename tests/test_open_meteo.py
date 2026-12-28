from unittest.mock import MagicMock

from resp_mvp.sources.open_meteo import fetch_weather_daily


def test_fetch_weather_daily_parses_daily_payload():
    response = MagicMock()
    response.status_code = 200
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "daily": {
            "time": ["2025-01-01", "2025-01-02"],
            "temperature_2m_max": [20.0, 21.0],
            "temperature_2m_min": [8.0, 4.0],
            "temperature_2m_mean": [14.0, 12.0],
            "precipitation_sum": [0.0, 2.5],
        }
    }
    session = MagicMock()
    session.get.return_value = response

    df = fetch_weather_daily(
        "2025-01-01",
        "2025-01-02",
        regions={"Region A": (-33.45, -70.67)},
        session=session,
    )

    assert len(df) == 2
    assert list(df.columns) == [
        "region_name",
        "date",
        "tmax_c",
        "tmin_c",
        "tmean_c",
        "precip_mm",
    ]
    assert df["region_name"].iloc[0] == "Region A"
    call = session.get.call_args
    assert call.kwargs["params"]["timezone"] == "America/Santiago"
    assert call.kwargs["params"]["latitude"].startswith("-33.45")
    assert call.kwargs["params"]["daily"] == (
        "temperature_2m_max,temperature_2m_min,"
        "temperature_2m_mean,precipitation_sum"
    )
