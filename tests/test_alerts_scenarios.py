import numpy as np
import pandas as pd

from resp_mvp.alerts import assign_alert_level, build_alerts, evaluate_alerts
from resp_mvp.scenarios import build_scenarios, compute_cold_response


def _gold():
    rows = []
    for year in [2023, 2024, 2025]:
        for week in [20, 21, 22, 23]:
            rows.append(
                {
                    "health_service_code": "s1",
                    "health_service_name": "Servicio 1",
                    "region_name": "Region A",
                    "year": year,
                    "epi_week": week,
                    "week_index": year * 100 + week,
                    "consultations_total_respiratory": 100 * (year - 2022),
                    "is_partial_week": False,
                    "is_winter_season": True,
                    "cold_days_le5": 5 if week >= 22 else 0,
                }
            )
    return pd.DataFrame(rows)


def _forecast():
    return pd.DataFrame(
        {
            "health_service_code": ["s1", "s1"],
            "region_name": ["Region A", "Region A"],
            "origin_week_index": [202499, 202499],
            "target_week_index": [202501, 202502],
            "target_year": [2025, 2025],
            "target_epi_week": [21, 22],
            "horizon": [1, 2],
            "actual": [200, 300],
            "p10": [100, 120],
            "p50": [150, 180],
            "p90": [210, 260],
            "p95": [240, 300],
        }
    )


def test_assign_alert_levels():
    levels = assign_alert_level(
        np.array([100.0, 120.0, 140.0, 170.0]),
        np.array([100.0, 100.0, 100.0, 100.0]),
    )
    assert levels.tolist() == ["verde", "amarilla", "naranja", "roja"]


def test_seasonal_baseline_uses_prior_years_only():
    gold = _gold()
    forecast = _forecast()
    alerts = build_alerts(forecast, gold)
    # Baseline for 2025 week 21 must come from prior years, median of [100, 200] = 150.
    row = alerts[alerts["target_epi_week"] == 21].iloc[0]
    assert row["baseline_expected"] == 150.0
    assert row["health_service_name"] == "Servicio 1"


def test_evaluate_alerts_metrics():
    alerts = build_alerts(_forecast(), _gold())
    evaluation = evaluate_alerts(alerts)
    overall = evaluation[evaluation["horizon"] == "all"].iloc[0]
    assert overall["rows"] == 2
    assert 0.0 <= overall["precision"] <= 1.0
    assert 0.0 <= overall["recall"] <= 1.0


def test_cold_response_and_scenarios():
    gold = _gold()
    response = compute_cold_response(gold)
    assert len(response) == 1
    assert response.iloc[0]["cold_response_ratio"] >= 1.0

    scenarios = build_scenarios(_forecast(), gold)
    assert set(scenarios["scenario"]) == {"normal", "frio_moderado", "frio_extremo"}
    assert len(scenarios) == 6
    normal = scenarios[
        (scenarios["scenario"] == "normal") & (scenarios["horizon"] == 1)
    ].iloc[0]
    assert normal["uplift_factor"] == 1.0
    extreme = scenarios[
        (scenarios["scenario"] == "frio_extremo") & (scenarios["horizon"] == 1)
    ].iloc[0]
    assert extreme["expected_p50"] >= normal["expected_p50"]
