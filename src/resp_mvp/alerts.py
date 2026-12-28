"""Respiratory demand alert layer based on seasonal baseline and P90/P95 forecasts."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

TARGET_COL = "consultations_total_respiratory"
ALERT_ORDER = {"verde": 0, "amarilla": 1, "naranja": 2, "roja": 3}


def seasonal_baseline(gold: pd.DataFrame, forecast: pd.DataFrame) -> pd.DataFrame:
    """Attach expected seasonal baseline using only years before target_year."""
    clean = gold.copy()
    clean["is_partial_week"] = clean["is_partial_week"].fillna(False).astype(bool)
    clean = clean[~clean["is_partial_week"]]
    frames = []
    for target_year in sorted(forecast["target_year"].dropna().unique()):
        sub = forecast[forecast["target_year"] == target_year].copy()
        history = clean[clean["year"] < target_year]
        global_median = float(history[TARGET_COL].median()) if len(history) else 1.0
        service_median = (
            history.groupby("health_service_code")[TARGET_COL].median()
            if len(history)
            else pd.Series(dtype=float)
        )
        week_median = (
            history.groupby(["health_service_code", "epi_week"])[TARGET_COL]
            .median()
            if len(history)
            else pd.Series(dtype=float)
        )
        keys = list(
            zip(
                sub["health_service_code"].astype(str),
                sub["target_epi_week"].astype(int),
            )
        )
        week_values = np.array([week_median.get(key, np.nan) for key in keys])
        service_values = (
            sub["health_service_code"].astype(str).map(service_median).to_numpy()
        )
        baseline = np.where(np.isnan(week_values), service_values, week_values)
        baseline = np.where(np.isnan(baseline), global_median, baseline)
        sub["baseline_expected"] = np.maximum(baseline.astype(float), 1.0)
        frames.append(sub)
    return pd.concat(frames, ignore_index=True)


def assign_alert_level(p90: np.ndarray, baseline: np.ndarray) -> np.ndarray:
    ratio = np.asarray(p90, dtype=float) / np.maximum(
        np.asarray(baseline, dtype=float), 1.0
    )
    return np.select(
        [ratio >= 1.5, ratio >= 1.3, ratio >= 1.15],
        ["roja", "naranja", "amarilla"],
        default="verde",
    )


def build_alerts(forecast: pd.DataFrame, gold: pd.DataFrame) -> pd.DataFrame:
    data = forecast.copy()
    service_names = (
        gold.sort_values("week_index")
        .drop_duplicates("health_service_code", keep="last")
        .set_index("health_service_code")["health_service_name"]
    )
    data["health_service_name"] = (
        data["health_service_code"].astype(str).map(service_names)
    )
    data = seasonal_baseline(gold, data)
    data["p90_baseline_ratio"] = (
        data["p90"].astype(float) / data["baseline_expected"].astype(float)
    )
    data["alert_level"] = assign_alert_level(
        data["p90"].to_numpy(dtype=float),
        data["baseline_expected"].to_numpy(dtype=float),
    )
    data["is_excess_event"] = data["actual"].astype(float) >= (
        1.3 * data["baseline_expected"].astype(float)
    )
    data["alert_positive"] = data["alert_level"].isin(["naranja", "roja"])
    return data.sort_values(
        ["origin_week_index", "horizon", "health_service_code"]
    ).reset_index(drop=True)


def evaluate_alerts(alerts: pd.DataFrame) -> pd.DataFrame:
    def slice_metrics(frame: pd.DataFrame) -> dict[str, Any]:
        tp = int((frame["alert_positive"] & frame["is_excess_event"]).sum())
        fp = int((frame["alert_positive"] & ~frame["is_excess_event"]).sum())
        fn = int((~frame["alert_positive"] & frame["is_excess_event"]).sum())
        tn = int((~frame["alert_positive"] & ~frame["is_excess_event"]).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )
        rows = int(len(frame))
        return {
            "rows": rows,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
            "base_rate": float((tp + fn) / rows) if rows else 0.0,
            "alert_rate": float((tp + fp) / rows) if rows else 0.0,
        }

    rows = [{"horizon": "all", **slice_metrics(alerts)}]
    for horizon in sorted(alerts["horizon"].unique()):
        subset = alerts[alerts["horizon"] == horizon]
        rows.append({"horizon": str(int(horizon)), **slice_metrics(subset)})
    frame = pd.DataFrame(rows)
    frame["_order"] = frame["horizon"].map(
        lambda value: 0 if value == "all" else int(value)
    )
    return frame.sort_values("_order").drop(columns="_order").reset_index(drop=True)
