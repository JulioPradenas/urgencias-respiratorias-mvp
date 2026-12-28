import pandas as pd

from resp_mvp.aggregate import aggregate_deis_weekly, aggregate_weather_weekly


def test_aggregate_deis_weekly_grain():
    df = pd.DataFrame(
        {
            "year": [2025, 2025, 2025],
            "epi_week": [29, 29, 30],
            "week_index": [1, 1, 2],
            "week_start_date": pd.to_datetime(
                ["2025-07-14", "2025-07-14", "2025-07-21"]
            ),
            "health_service_code": ["9", "9", "9"],
            "health_service_name": ["SSMN", "SSMN", "SSMN"],
            "region_code": ["13", "13", "13"],
            "region_name": ["Metropolitana", "Metropolitana", "Metropolitana"],
            "row_kind": ["consultations", "consultations", "consultations"],
            "cause_key": ["ira_alta", "ira_alta", "ira_alta"],
            "establishment_code": ["e1", "e2", "e1"],
            "total": [10, 5, 7],
            "age_under_1": [1, 0, 0],
            "age_1_4": [2, 1, 1],
            "age_5_14": [3, 2, 2],
            "age_15_64": [3, 2, 3],
            "age_65_plus": [1, 0, 1],
        }
    )

    result = aggregate_deis_weekly(df)

    assert len(result) == 2
    first = result.iloc[0]
    assert first["total"] == 15
    assert first["establishment_count"] == 2
    assert result["week_index"].tolist() == [1, 2]


def test_aggregate_weather_weekly_cold_days():
    daily = pd.DataFrame(
        {
            "region_name": ["Region A"] * 4,
            "date": pd.to_datetime(
                ["2025-07-14", "2025-07-15", "2025-07-16", "2025-07-21"]
            ),
            "tmax_c": [12.0, 11.0, 13.0, 14.0],
            "tmin_c": [6.0, 4.0, 1.0, 3.0],
            "tmean_c": [9.0, 7.0, 7.0, 8.0],
            "precip_mm": [0.0, 1.0, 0.0, 2.0],
        }
    )

    result = aggregate_weather_weekly(daily)

    assert len(result) == 2
    first = result.iloc[0]
    assert first["days"] == 3
    assert first["cold_days_le5"] == 2
    assert first["cold_days_le2"] == 1
    assert first["precip_total_mm"] == 1.0
