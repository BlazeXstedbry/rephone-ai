"""Independent Advanced Valuation Model using Scikit-learn RandomForestRegressor."""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.config import RANDOM_SEED
from app.ml.evaluation import compute_empirical_residual_quantiles, compute_regression_metrics
from app.ml.preprocessing import BASELINE_TARGET

CANDIDATE_NUMERIC_FEATURES = [
    "launch_price_inr",
    "launch_year",
    "age_years",
    "ram_gb",
    "storage_gb",
    "display_hz",
    "battery_health_pct",
    "camera_mp",
]

CANDIDATE_CATEGORICAL_FEATURES = [
    "brand",
    "model",
    "city",
    "seller_type",
    "processor",
    "condition",
    "screen_crack",
    "scratches",
    "box",
    "charger",
    "invoice",
    "warranty",
    "network",
    "repair_history",
]


def select_usable_features(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Inspect existing columns with genuine variation (>1 unique non-null value)."""
    num_cols = [
        c for c in CANDIDATE_NUMERIC_FEATURES
        if c in df.columns and df[c].dropna().nunique() > 1
    ]
    cat_cols = [
        c for c in CANDIDATE_CATEGORICAL_FEATURES
        if c in df.columns and df[c].dropna().nunique() > 1
    ]
    return num_cols, cat_cols


def _build_pipeline(num_cols: list[str], cat_cols: list[str]) -> Pipeline:
    transformers = []
    if num_cols:
        transformers.append(
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median", add_indicator=True))]), num_cols)
        )
    if cat_cols:
        transformers.append(
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="constant", fill_value="Unknown / Not recorded")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                cat_cols,
            )
        )

    preprocessor = ColumnTransformer(transformers=transformers, remainder="drop")
    rf = RandomForestRegressor(
        n_estimators=200,
        random_state=RANDOM_SEED,
        min_samples_leaf=2,
        n_jobs=-1,
    )
    return Pipeline([("preprocessor", preprocessor), ("regressor", rf)])


def _extract_grouped_feature_importances(
    pipeline: Pipeline,
    num_cols: list[str],
    cat_cols: list[str],
) -> list[dict[str, Any]]:
    """Aggregate one-hot encoded and missingness-indicator importances back to raw input features."""
    preprocessor = pipeline.named_steps["preprocessor"]
    rf = pipeline.named_steps["regressor"]
    importances = rf.feature_importances_
    out_names = preprocessor.get_feature_names_out()

    grouped: dict[str, float] = {c: 0.0 for c in num_cols + cat_cols}
    for name, imp in zip(out_names, importances):
        if name.startswith("num__missingindicator_"):
            raw = name[len("num__missingindicator_"):]
            grouped[raw] = grouped.get(raw, 0.0) + float(imp)
        elif name.startswith("num__"):
            raw = name[len("num__"):]
            grouped[raw] = grouped.get(raw, 0.0) + float(imp)
        elif name.startswith("cat__"):
            rest = name[len("cat__"):]
            matched = next((c for c in cat_cols if rest.startswith(c + "_")), rest)
            grouped[matched] = grouped.get(matched, 0.0) + float(imp)

    ranked = sorted(grouped.items(), key=lambda kv: kv[1], reverse=True)
    return [{"feature": k, "importance": round(float(v), 6)} for k, v in ranked]


def train_and_evaluate_advanced(
    df: pd.DataFrame,
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    model_version: str = "v1.0.0",
    dataset_checksum: str = "",
) -> dict[str, Any] | None:
    """Train RandomForestRegressor on exact same train/test indices, compute overfitting gap & importances."""
    num_cols, cat_cols = select_usable_features(df)
    if len(num_cols) + len(cat_cols) < 3:
        return None

    feature_cols = num_cols + cat_cols
    X_all = df[feature_cols].copy()
    y_all = df[BASELINE_TARGET].to_numpy(dtype=np.float64)

    X_train = X_all.iloc[train_idx]
    y_train = y_all[train_idx]
    X_test = X_all.iloc[test_idx]
    y_test = y_all[test_idx]

    eval_pipe = _build_pipeline(num_cols, cat_cols)
    t0 = time.perf_counter()
    eval_pipe.fit(X_train, y_train)
    eval_ms = (time.perf_counter() - t0) * 1000.0

    train_preds = eval_pipe.predict(X_train)
    test_preds = eval_pipe.predict(X_test)

    train_metrics = compute_regression_metrics(y_train, train_preds)
    test_metrics = compute_regression_metrics(y_test, test_preds)
    residual_quantiles = compute_empirical_residual_quantiles(y_test, test_preds)

    r2_gap = round(train_metrics["r2"] - test_metrics["r2"], 6)
    mae_gap = round(test_metrics["mae"] - train_metrics["mae"], 2)

    gini_importances = _extract_grouped_feature_importances(eval_pipe, num_cols, cat_cols)

    # Permutation importance on held-out test set
    perm = permutation_importance(
        eval_pipe, X_test, y_test, n_repeats=5, random_state=RANDOM_SEED, scoring="neg_mean_absolute_error"
    )
    perm_ranked = sorted(
        [
            {
                "feature": col,
                "mae_increase_inr": round(float(mean_imp), 2),
                "std_inr": round(float(std_imp), 2),
            }
            for col, mean_imp, std_imp in zip(feature_cols, perm.importances_mean, perm.importances_std)
        ],
        key=lambda item: item["mae_increase_inr"],
        reverse=True,
    )

    # Fit final deployment pipeline on ALL accepted rows
    deploy_pipe = _build_pipeline(num_cols, cat_cols)
    t1 = time.perf_counter()
    deploy_pipe.fit(X_all, y_all)
    deploy_ms = (time.perf_counter() - t1) * 1000.0

    # Default fallbacks (explicit unknown category for optional categoricals; training medians for numeric)
    defaults: dict[str, Any] = {}
    for c in num_cols:
        defaults[c] = float(X_train[c].median())
    for c in cat_cols:
        defaults[c] = "Unknown / Not recorded"

    categories: dict[str, list[str]] = {
        c: sorted(df[c].dropna().astype(str).unique().tolist()) for c in cat_cols
    }

    trained_at = datetime.now(timezone.utc).isoformat()

    artifact = {
        "model_version": model_version,
        "trained_at_utc": trained_at,
        "dataset_checksum": dataset_checksum,
        "algorithm": "Scikit-learn RandomForestRegressor (n_estimators=200, min_samples_leaf=2)",
        "numeric_features": num_cols,
        "categorical_features": cat_cols,
        "feature_columns": feature_cols,
        "defaults": defaults,
        "categories": categories,
        "residual_quantiles": residual_quantiles,
        "gini_feature_importance": gini_importances,
        "permutation_importance": perm_ranked,
        "pipeline": deploy_pipe,
    }

    metrics = {
        "available": True,
        "model_version": model_version,
        "algorithm": artifact["algorithm"],
        "numeric_features": num_cols,
        "categorical_features": cat_cols,
        "held_out_test": test_metrics,
        "train": train_metrics,
        "overfitting_diagnostics": {
            "train_minus_test_r2_gap": r2_gap,
            "test_minus_train_mae_inr": mae_gap,
            "note": (
                "Positive R² gap indicates variance between training fit and held-out test generalization; "
                "all metrics are evaluated on the exact same 20% test split as baseline models."
            ),
        },
        "training_time_ms": round(eval_ms, 2),
        "deploy_training_time_ms": round(deploy_ms, 2),
        "residual_quantiles": residual_quantiles,
        "gini_feature_importance": gini_importances,
        "permutation_importance": perm_ranked,
    }

    return {"artifact": artifact, "metrics": metrics}
