import numpy as np
import pandas as pd

from resp_mvp.forecast import forecast_backtest, make_supervised


def _weekly_frame(weeks=160, services=("s1", "s2")):
    frames = []
    for index, service in enumerate(services):
        week_index = np.arange(1, weeks + 1)
        epi_week = ((week_index - 1) % 52) + 1
        seasonal = 0.5 + 0.3 * np.sin(2 * np.pi * epi_week / 52.0)
        target = (1000 * (1 + index * 0.3) * seasonal).round().astype(int)
        frames.append(
            pd.DataFrame(
                {
                    "health_service_code": service,
                    "region_name": "Region A",
                    "week_index": week_index,
                    "year": 2019 + (week_index - 1) // 52,
                    "epi_week": epi_week,
                    "consultations_total_respiratory": target,
                    "is_partial_week": False,
                    "tmin_mean_c": 10.0 + 2 * np.sin(epi_week / 6),
                    "cold_days_le5": (epi_week % 7 < 3).astype(int),
                    "precip_total_mm": 5.0,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def test_make_supervised_has_no_future_leakage():
    df = _weekly_frame(weeks=80, services=("s1",))
    supervised = make_supervised(df, horizons=(1, 3))

    row_h1 = supervised[
        (supervised["horizon"] == 1) & (supervised["origin_week_index"] == 60)
    ].iloc[0]
    row_h3 = supervised[
        (supervised["horizon"] == 3) & (supervised["origin_week_index"] == 60)
    ].iloc[0]
    # Features at origin week 60 are identical for both horizons.
    assert row_h1["lag_0"] == row_h3["lag_0"]
    assert row_h1["roll_mean_4"] == row_h3["roll_mean_4"]
    assert row_h1["target_week_index"] == 61
    assert row_h3["target_week_index"] == 63
    assert row_h1["y"] == df.loc[
        df["week_index"] == 61, "consultations_total_respiratory"
    ].iloc[0]
    assert row_h3["y"] == df.loc[
        df["week_index"] == 63, "consultations_total_respiratory"
    ].iloc[0]


def test_partial_weeks_are_excluded():
    df = _weekly_frame(weeks=100, services=("s1",))
    df.loc[df["week_index"] == 100, "is_partial_week"] = True
    supervised = make_supervised(df, horizons=(1, 2))
    assert supervised["target_week_index"].max() == 99


def test_backtest_quantiles_ordered_and_metrics():
    df = _weekly_frame(weeks=160)
    forecast, metrics = forecast_backtest(
        df, holdout_weeks=26, horizons=(1, 2, 3, 4), backend="baseline"
    )

    assert not forecast.empty
    assert {"actual", "p10", "p50", "p90", "p95", "horizon"}.issubset(
        forecast.columns
    )
    assert (forecast["p10"] <= forecast["p50"]).all()
    assert (forecast["p50"] <= forecast["p90"]).all()
    assert (forecast["p90"] <= forecast["p95"]).all()
    assert metrics["backend"] == "baseline"
    assert metrics["overall"]["rows"] == len(forecast)
    assert {"mae", "pinball_loss", "coverage_p10_p90", "coverage_p50_p95"} <= set(
        metrics["overall"]
    )
    assert set(metrics["by_horizon"]) == {"1", "2", "3", "4"}


def test_backtest_holdout_is_last_weeks():
    df = _weekly_frame(weeks=150, services=("s1",))
    forecast, _ = forecast_backtest(
        df, holdout_weeks=20, horizons=(1, 2), backend="baseline"
    )
    max_target = 150
    cutoff = max_target - 20
    assert forecast["target_week_index"].min() > cutoff
    assert forecast["target_week_index"].max() <= max_target
