"""Probabilistic weekly respiratory emergency forecasting with temporal backtest."""

from __future__ import annotations

import bisect
from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd

DEFAULT_HORIZONS = (1, 2, 3, 4)
DEFAULT_QUANTILES = (0.1, 0.5, 0.9, 0.95)
TARGET_COL = "consultations_total_respiratory"
TARGET_CALENDAR = ["target_year", "target_epi_week", "target_is_winter"]


def _qcol(q: float) -> str:
    return f"p{int(round(q * 100))}"


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    required = {
        "health_service_code",
        "week_index",
        "year",
        "epi_week",
        TARGET_COL,
        "is_partial_week",
    }
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"missing required columns: {missing}")
    data = df.copy()
    data["is_partial_week"] = data["is_partial_week"].fillna(False).astype(bool)
    data = data[~data["is_partial_week"]].copy()
    data = data.sort_values(["health_service_code", "week_index"]).reset_index(drop=True)
    data["service_code_num"] = (
        data["health_service_code"].astype(str).astype("category").cat.codes
    )
    for column in ["tmin_mean_c", "cold_days_le5", "precip_total_mm"]:
        if column not in data.columns:
            data[column] = np.nan
        data[column] = pd.to_numeric(data[column], errors="coerce")
    if "region_name" not in data.columns:
        data["region_name"] = ""
    return data


def make_supervised(
    df: pd.DataFrame,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
) -> pd.DataFrame:
    data = _prepare(df)
    grouped = data.groupby("health_service_code", sort=False)
    target = data[TARGET_COL]

    data["lag_0"] = target
    data["lag_1"] = grouped[TARGET_COL].shift(1)
    data["lag_2"] = grouped[TARGET_COL].shift(2)
    data["lag_4"] = grouped[TARGET_COL].shift(4)
    data["lag_52"] = grouped[TARGET_COL].shift(52)
    data["roll_mean_4"] = grouped[TARGET_COL].transform(
        lambda s: s.rolling(4, min_periods=2).mean()
    )
    data["roll_mean_8"] = grouped[TARGET_COL].transform(
        lambda s: s.rolling(8, min_periods=4).mean()
    )
    data["roll_max_4"] = grouped[TARGET_COL].transform(
        lambda s: s.rolling(4, min_periods=2).max()
    )
    for column in ["tmin_mean_c", "cold_days_le5", "precip_total_mm"]:
        data[f"origin_{column}"] = data[column]
        data[f"origin_{column}_roll4"] = grouped[column].transform(
            lambda s: s.rolling(4, min_periods=2).mean()
        )

    origin_features = [
        "service_code_num",
        "lag_0",
        "lag_1",
        "lag_2",
        "lag_4",
        "lag_52",
        "roll_mean_4",
        "roll_mean_8",
        "roll_max_4",
        "origin_tmin_mean_c",
        "origin_cold_days_le5",
        "origin_precip_total_mm",
        "origin_tmin_mean_c_roll4",
        "origin_cold_days_le5_roll4",
        "origin_precip_total_mm_roll4",
    ]
    frames = []
    for horizon in horizons:
        frame = pd.DataFrame(
            {
                "health_service_code": data["health_service_code"],
                "region_name": data["region_name"],
                "origin_week_index": data["week_index"],
                "target_week_index": grouped["week_index"].shift(-horizon),
                "target_year": grouped["year"].shift(-horizon),
                "target_epi_week": grouped["epi_week"].shift(-horizon),
                "horizon": horizon,
                "y": grouped[TARGET_COL].shift(-horizon),
            }
        )
        for column in origin_features:
            frame[column] = data[column]
        target_week = frame["target_epi_week"].astype(float)
        frame["target_week_sin"] = np.sin(2 * np.pi * target_week / 52.0)
        frame["target_week_cos"] = np.cos(2 * np.pi * target_week / 52.0)
        frame["target_is_winter"] = target_week.between(18, 38).astype(float)
        frames.append(frame)
    supervised = pd.concat(frames, ignore_index=True)
    supervised = supervised.dropna(
        subset=["y", "target_week_index", "origin_week_index", "roll_mean_4"]
    ).reset_index(drop=True)
    return supervised


def feature_columns() -> list[str]:
    return [
        "service_code_num",
        "horizon",
        "lag_0",
        "lag_1",
        "lag_2",
        "lag_4",
        "lag_52",
        "roll_mean_4",
        "roll_mean_8",
        "roll_max_4",
        "origin_tmin_mean_c",
        "origin_cold_days_le5",
        "origin_precip_total_mm",
        "origin_tmin_mean_c_roll4",
        "origin_cold_days_le5_roll4",
        "origin_precip_total_mm_roll4",
        "target_week_sin",
        "target_week_cos",
        "target_is_winter",
    ]


def _lgbm_predictions(
    train: pd.DataFrame,
    test: pd.DataFrame,
    quantiles: Sequence[float],
    seed: int,
) -> np.ndarray | None:
    try:
        from lightgbm import LGBMRegressor
    except ImportError:
        return None
    columns = feature_columns()
    predictions = np.zeros((len(test), len(quantiles)))
    for index, quantile in enumerate(quantiles):
        model = LGBMRegressor(
            objective="quantile",
            alpha=quantile,
            n_estimators=300,
            learning_rate=0.05,
            num_leaves=31,
            min_child_samples=20,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=seed,
            n_jobs=-1,
            verbosity=-1,
        )
        model.fit(train[columns], train["y"])
        predictions[:, index] = model.predict(test[columns])
    predictions = np.clip(predictions, 0.0, None)
    predictions.sort(axis=1)
    return predictions


def _baseline_predictions(
    clean: pd.DataFrame,
    test: pd.DataFrame,
    quantiles: Sequence[float],
) -> np.ndarray:
    history: dict[str, tuple[list[int], list[float]]] = {}
    for service, group in clean.groupby("health_service_code", sort=False):
        ordered = group.sort_values("week_index")
        history[str(service)] = (
            ordered["week_index"].astype(int).tolist(),
            ordered[TARGET_COL].astype(float).tolist(),
        )
    cache: dict[tuple[str, int], np.ndarray] = {}
    rows = []
    for service, origin in zip(
        test["health_service_code"].astype(str),
        test["origin_week_index"].astype(int),
        strict=True,
    ):
        key = (service, origin)
        if key not in cache:
            weeks, values = history.get(service, ([], []))
            position = bisect.bisect_right(weeks, origin)
            window = values[max(0, position - 52) : position]
            if not window:
                window = clean[TARGET_COL].astype(float).tolist()
            cache[key] = np.quantile(window, list(quantiles))
        rows.append(cache[key])
    predictions = np.array(rows, dtype=float)
    predictions = np.clip(predictions, 0.0, None)
    predictions.sort(axis=1)
    return predictions


def _metrics_for_slice(
    actual: np.ndarray,
    values: np.ndarray,
    quantiles: Sequence[float],
) -> dict[str, float]:
    qnames = [_qcol(q) for q in quantiles]
    losses = []
    for index, quantile in enumerate(quantiles):
        diff = actual - values[:, index]
        losses.append(float(np.mean(np.maximum(quantile * diff, (quantile - 1) * diff))))
    median_index = qnames.index(_qcol(0.5)) if _qcol(0.5) in qnames else 0
    p10_index = qnames.index(_qcol(0.1)) if _qcol(0.1) in qnames else 0
    p90_index = qnames.index(_qcol(0.9)) if _qcol(0.9) in qnames else len(qnames) - 1
    p95_index = qnames.index(_qcol(0.95)) if _qcol(0.95) in qnames else len(qnames) - 1
    return {
        "rows": int(len(actual)),
        "mae": float(np.mean(np.abs(actual - values[:, median_index]))),
        "pinball_loss": float(np.mean(losses)),
        "coverage_p10_p90": float(
            np.mean((actual >= values[:, p10_index]) & (actual <= values[:, p90_index]))
        ),
        "coverage_p50_p95": float(
            np.mean((actual >= values[:, median_index]) & (actual <= values[:, p95_index]))
        ),
    }


def forecast_backtest(
    df: pd.DataFrame,
    holdout_weeks: int = 52,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    quantiles: Sequence[float] = DEFAULT_QUANTILES,
    seed: int = 42,
    backend: str = "auto",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    if holdout_weeks <= 0:
        raise ValueError("holdout_weeks must be positive")
    ordered_quantiles = sorted(quantiles)
    qnames = [_qcol(q) for q in ordered_quantiles]
    clean = _prepare(df)
    if clean.empty:
        raise ValueError("no complete weeks available after removing partial weeks")
    supervised = make_supervised(df, horizons=horizons)
    max_target_week = int(supervised["target_week_index"].max())
    cutoff = max_target_week - holdout_weeks
    train = supervised[supervised["target_week_index"] <= cutoff].reset_index(drop=True)
    test = supervised[supervised["target_week_index"] > cutoff].reset_index(drop=True)
    if train.empty or test.empty:
        raise ValueError("not enough history for the requested holdout_weeks")

    used_backend = backend
    predictions = None
    if backend in ("auto", "lightgbm"):
        predictions = _lgbm_predictions(train, test, ordered_quantiles, seed)
        if predictions is not None:
            used_backend = "lightgbm"
    if predictions is None:
        if backend == "lightgbm":
            raise RuntimeError("lightgbm is not installed")
        predictions = _baseline_predictions(clean, test, ordered_quantiles)
        used_backend = "baseline"

    result = test[
        [
            "health_service_code",
            "region_name",
            "origin_week_index",
            "target_week_index",
            "target_year",
            "target_epi_week",
            "horizon",
            "y",
        ]
    ].copy()
    result = result.rename(columns={"y": "actual"})
    for index, qname in enumerate(qnames):
        result[qname] = predictions[:, index]

    actual = result["actual"].to_numpy(dtype=float)
    metrics: dict[str, Any] = {
        "backend": used_backend,
        "holdout_weeks": int(holdout_weeks),
        "horizons": list(horizons),
        "quantiles": list(ordered_quantiles),
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "overall": _metrics_for_slice(actual, predictions, ordered_quantiles),
        "by_horizon": {},
    }
    for horizon in horizons:
        mask = result["horizon"] == horizon
        if mask.any():
            metrics["by_horizon"][str(int(horizon))] = _metrics_for_slice(
                actual[mask.to_numpy()],
                predictions[mask.to_numpy()],
                ordered_quantiles,
            )
    return result, metrics


def metrics_to_frame(metrics: dict[str, Any]) -> pd.DataFrame:
    rows = [{"horizon": "all", **metrics["overall"]}]
    for horizon, values in metrics["by_horizon"].items():
        rows.append({"horizon": str(int(horizon)), **values})
    frame = pd.DataFrame(rows)
    frame["_order"] = frame["horizon"].map(
        lambda value: 0 if value == "all" else int(value)
    )
    return (
        frame.sort_values("_order")
        .drop(columns="_order")
        .reset_index(drop=True)
    )


def _lgbm_predict_frames(
    train: pd.DataFrame,
    frames: Sequence[pd.DataFrame],
    quantiles: Sequence[float],
    seed: int,
) -> list[np.ndarray] | None:
    try:
        from lightgbm import LGBMRegressor
    except ImportError:
        return None
    columns = feature_columns()
    models = []
    for quantile in quantiles:
        model = LGBMRegressor(
            objective="quantile",
            alpha=quantile,
            n_estimators=300,
            learning_rate=0.05,
            num_leaves=31,
            min_child_samples=20,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=seed,
            n_jobs=-1,
            verbosity=-1,
        )
        model.fit(train[columns], train["y"])
        models.append(model)
    outputs = []
    for frame in frames:
        matrix = np.column_stack([model.predict(frame[columns]) for model in models])
        outputs.append(np.clip(matrix, 0.0, None))
    return outputs


def calibration_adjustments(
    cal_frame: pd.DataFrame,
    cal_predictions: np.ndarray,
    quantiles: Sequence[float],
    horizons: Sequence[int],
) -> dict[tuple[int, int], float]:
    """Conformal quantile adjustments per horizon and quantile."""
    adjustments: dict[tuple[int, int], float] = {}
    for horizon in horizons:
        mask = (cal_frame["horizon"] == horizon).to_numpy()
        if mask.sum() < 20:
            mask = np.ones(len(cal_frame), dtype=bool)
        actual = cal_frame.loc[mask, "y"].to_numpy(dtype=float)
        residual_matrix = actual[:, None] - cal_predictions[mask]
        n_rows = len(actual)
        for index, quantile in enumerate(quantiles):
            level = min(1.0, np.ceil((n_rows + 1) * quantile) / n_rows)
            adjustments[(int(horizon), index)] = float(
                np.quantile(residual_matrix[:, index], level)
            )
    return adjustments


def apply_calibration(
    predictions: np.ndarray,
    horizons: np.ndarray,
    adjustments: dict[tuple[int, int], float],
    quantiles: Sequence[float],
) -> np.ndarray:
    calibrated = predictions.copy()
    for row_index, horizon in enumerate(horizons):
        for q_index in range(len(quantiles)):
            calibrated[row_index, q_index] += adjustments.get(
                (int(horizon), q_index), 0.0
            )
    calibrated = np.clip(calibrated, 0.0, None)
    calibrated.sort(axis=1)
    return calibrated


def _comparison_rows(
    variant: str,
    actual: np.ndarray,
    predictions: np.ndarray,
    horizons: np.ndarray,
    quantiles: Sequence[float],
    horizon_values: Sequence[int],
) -> list[dict[str, Any]]:
    rows = [
        {
            "variant": variant,
            "horizon": "all",
            **_metrics_for_slice(actual, predictions, quantiles),
        }
    ]
    for horizon in horizon_values:
        mask = horizons == horizon
        if mask.any():
            rows.append(
                {
                    "variant": variant,
                    "horizon": str(int(horizon)),
                    **_metrics_for_slice(
                        actual[mask], predictions[mask], quantiles
                    ),
                }
            )
    return rows


def forecast_backtest_calibrated(
    df: pd.DataFrame,
    holdout_weeks: int = 52,
    calibration_weeks: int = 52,
    horizons: Sequence[int] = DEFAULT_HORIZONS,
    quantiles: Sequence[float] = DEFAULT_QUANTILES,
    seed: int = 42,
    backend: str = "auto",
) -> tuple[pd.DataFrame, dict[str, Any], pd.DataFrame]:
    """Backtest with baseline and calibrated LightGBM quantiles."""
    if holdout_weeks <= 0 or calibration_weeks <= 0:
        raise ValueError("holdout_weeks and calibration_weeks must be positive")
    ordered_quantiles = sorted(quantiles)
    qnames = [_qcol(q) for q in ordered_quantiles]
    clean = _prepare(df)
    supervised = make_supervised(df, horizons=horizons)
    max_target_week = int(supervised["target_week_index"].max())
    cutoff_test = max_target_week - holdout_weeks
    train_all = supervised[
        supervised["target_week_index"] <= cutoff_test
    ].reset_index(drop=True)
    test = supervised[
        supervised["target_week_index"] > cutoff_test
    ].reset_index(drop=True)
    if train_all.empty or test.empty:
        raise ValueError("not enough history for the requested holdout_weeks")

    actual = test["y"].to_numpy(dtype=float)
    horizons_array = test["horizon"].to_numpy(dtype=int)
    baseline_preds = _baseline_predictions(clean, test, ordered_quantiles)
    comparison_rows = _comparison_rows(
        "baseline",
        actual,
        baseline_preds,
        horizons_array,
        ordered_quantiles,
        horizons,
    )

    chosen_preds = baseline_preds
    used_backend = "baseline"
    lgbm_available = backend in ("auto", "lightgbm")
    lgbm_preds = None
    calibrated_preds = None
    if lgbm_available:
        cal_cutoff = cutoff_test - calibration_weeks
        fit = train_all[train_all["target_week_index"] <= cal_cutoff].reset_index(
            drop=True
        )
        calibration = train_all[
            train_all["target_week_index"] > cal_cutoff
        ].reset_index(drop=True)
        if fit.empty or calibration.empty:
            if backend == "lightgbm":
                raise ValueError("not enough training history for calibration split")
            lgbm_available = False
        else:
            outputs = _lgbm_predict_frames(
                fit, [calibration, test], ordered_quantiles, seed
            )
            if outputs is None:
                if backend == "lightgbm":
                    raise RuntimeError("lightgbm is not installed")
                lgbm_available = False
            else:
                cal_raw, test_raw = outputs
                adjustments = calibration_adjustments(
                    calibration, cal_raw, ordered_quantiles, horizons
                )
                calibrated_preds = apply_calibration(
                    test_raw, horizons_array, adjustments, ordered_quantiles
                )
                lgbm_preds = test_raw.copy()
                lgbm_preds.sort(axis=1)
                comparison_rows += _comparison_rows(
                    "lightgbm_raw",
                    actual,
                    lgbm_preds,
                    horizons_array,
                    ordered_quantiles,
                    horizons,
                )
                comparison_rows += _comparison_rows(
                    "lightgbm_calibrated",
                    actual,
                    calibrated_preds,
                    horizons_array,
                    ordered_quantiles,
                    horizons,
                )
                chosen_preds = calibrated_preds
                used_backend = "lightgbm_calibrated"

    result = test[
        [
            "health_service_code",
            "region_name",
            "origin_week_index",
            "target_week_index",
            "target_year",
            "target_epi_week",
            "horizon",
            "y",
        ]
    ].copy()
    result = result.rename(columns={"y": "actual"})
    for index, qname in enumerate(qnames):
        result[qname] = chosen_preds[:, index]

    comparison = pd.DataFrame(comparison_rows)
    comparison["_order"] = comparison["horizon"].map(
        lambda value: 0 if value == "all" else int(value)
    )
    comparison = (
        comparison.sort_values(["variant", "_order"])
        .drop(columns="_order")
        .reset_index(drop=True)
    )
    metrics: dict[str, Any] = {
        "backend": used_backend,
        "holdout_weeks": int(holdout_weeks),
        "calibration_weeks": int(calibration_weeks),
        "horizons": list(horizons),
        "quantiles": list(ordered_quantiles),
        "train_rows": int(len(train_all)),
        "test_rows": int(len(test)),
        "overall": _metrics_for_slice(actual, chosen_preds, ordered_quantiles),
        "by_horizon": {},
        "variants": comparison[comparison["horizon"] == "all"]
        .set_index("variant")
        .drop(columns=["horizon"])
        .to_dict(orient="index"),
    }
    for horizon in horizons:
        mask = horizons_array == horizon
        if mask.any():
            metrics["by_horizon"][str(int(horizon))] = _metrics_for_slice(
                actual[mask], chosen_preds[mask], ordered_quantiles
            )
    return result, metrics, comparison
