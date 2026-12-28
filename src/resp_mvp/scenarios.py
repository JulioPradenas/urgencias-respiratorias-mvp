"""Observational cold-week demand scenarios (illustrative, not causal)."""

from __future__ import annotations

import numpy as np
import pandas as pd

TARGET_COL = "consultations_total_respiratory"


def compute_cold_response(gold: pd.DataFrame) -> pd.DataFrame:
    data = gold.copy()
    data["is_partial_week"] = data["is_partial_week"].fillna(False).astype(bool)
    data = data[~data["is_partial_week"]]
    if "is_winter_season" in data.columns:
        winter = data[data["is_winter_season"].fillna(False).astype(bool)]
    else:
        winter = data[data["epi_week"].between(18, 38)]
    rows = []
    for service, group in winter.groupby("health_service_code"):
        clean_group = group.dropna(subset=[TARGET_COL, "cold_days_le5"])
        cold = clean_group[clean_group["cold_days_le5"] >= 4]
        mild = clean_group[clean_group["cold_days_le5"] <= 1]
        if len(cold) > 0 and len(mild) > 0:
            cold_mean = float(cold[TARGET_COL].mean())
            mild_mean = float(mild[TARGET_COL].mean())
            ratio = cold_mean / max(mild_mean, 1.0)
        else:
            cold_mean = mild_mean = float("nan")
            ratio = 1.0
        rows.append(
            {
                "health_service_code": str(service),
                "cold_weeks": int(len(cold)),
                "mild_weeks": int(len(mild)),
                "cold_mean_consultations": cold_mean,
                "mild_mean_consultations": mild_mean,
                "cold_response_ratio": float(np.clip(ratio, 1.0, 2.5)),
            }
        )
    return pd.DataFrame(rows).sort_values("health_service_code").reset_index(drop=True)


def build_scenarios(forecast: pd.DataFrame, gold: pd.DataFrame) -> pd.DataFrame:
    response = compute_cold_response(gold)
    ratios = response.set_index("health_service_code")["cold_response_ratio"]
    data = forecast.copy()
    data["health_service_code"] = data["health_service_code"].astype(str)
    data["cold_response_ratio"] = (
        data["health_service_code"].map(ratios).fillna(1.0).clip(1.0, 2.5)
    )
    scenario_factors = {
        "normal": lambda ratio: pd.Series(1.0, index=ratio.index),
        "frio_moderado": lambda ratio: 1.0 + 0.5 * (ratio - 1.0),
        "frio_extremo": lambda ratio: ratio,
    }
    frames = []
    for scenario, factor_fn in scenario_factors.items():
        frame = data[
            [
                "health_service_code",
                "region_name",
                "origin_week_index",
                "target_week_index",
                "target_year",
                "target_epi_week",
                "horizon",
                "cold_response_ratio",
            ]
        ].copy()
        frame["scenario"] = scenario
        frame["uplift_factor"] = factor_fn(frame["cold_response_ratio"]).astype(float)
        frame["expected_p50"] = frame["uplift_factor"] * data["p50"].astype(float)
        frame["expected_p90"] = frame["uplift_factor"] * data["p90"].astype(float)
        frame["expected_p95"] = frame["uplift_factor"] * data["p95"].astype(float)
        frames.append(frame)
    result = pd.concat(frames, ignore_index=True)
    result = result.drop(columns=["cold_response_ratio"])
    return result.sort_values(
        ["origin_week_index", "horizon", "health_service_code", "scenario"]
    ).reset_index(drop=True)
