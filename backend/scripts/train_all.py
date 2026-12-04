#!/usr/bin/env python3
"""End-to-end training script: ensures DB is seeded, trains OLS/GD/RF from DB, persists artifacts & DB metadata."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import pandas as pd
from sqlalchemy import select, update

from app.config import (
    ADVANCED_MODEL_PATH,
    BASELINE_MODEL_PATH,
    GD_DEFAULT_ITERATIONS,
    GD_DEFAULT_LR,
    PRIMARY_RAW_CSV,
    RANDOM_SEED,
    TEST_SIZE,
)
from app.db.models import DatasetRecord, DatasetSource, ModelVersion, TrainingRun
from app.db.session import SessionLocal, init_db
from app.ml.data_loader import PRIMARY_INR_ADAPTER, compute_sha256
from app.ml.model_registry import registry
from app.ml.train_advanced import train_and_evaluate_advanced
from app.ml.train_baseline import create_reproducible_split_indices, train_and_evaluate_baseline
from scripts.import_dataset import import_primary_dataset


def _load_training_df_from_db(db) -> tuple[pd.DataFrame, DatasetSource]:
    source = db.scalar(select(DatasetSource).order_by(DatasetSource.id.asc()))
    if source is None:
        import_primary_dataset(db=db)
        db.commit()
        source = db.scalar(select(DatasetSource).order_by(DatasetSource.id.asc()))

    rows = db.scalars(
        select(DatasetRecord)
        .where(DatasetRecord.source_id == source.id)
        .order_by(DatasetRecord.source_row_id.asc())
    ).all()

    cols = [
        "brand", "model", "launch_price_inr", "launch_year", "age_years", "city",
        "seller_type", "ram_gb", "storage_gb", "processor", "display_hz",
        "battery_health_pct", "camera_mp", "condition", "screen_crack", "scratches",
        "box", "charger", "invoice", "warranty", "network", "repair_history",
        "estimated_resale_price_inr",
    ]
    data = [{c: getattr(r, c) for c in cols} for r in rows]
    return pd.DataFrame(data), source


def train_all(model_version: str = "v1.0.0") -> dict:
    init_db()
    import_primary_dataset()

    db = SessionLocal()
    try:
        clean_df, source = _load_training_df_from_db(db)
        checksum = source.checksum if source else compute_sha256(PRIMARY_RAW_CSV)

        train_idx, test_idx = create_reproducible_split_indices(
            len(clean_df), test_size=TEST_SIZE, random_state=RANDOM_SEED
        )

        baseline_out = train_and_evaluate_baseline(
            clean_df,
            train_idx=train_idx,
            test_idx=test_idx,
            learning_rate=GD_DEFAULT_LR,
            iterations=GD_DEFAULT_ITERATIONS,
            model_version=model_version,
            dataset_checksum=checksum,
            dataset_source=PRIMARY_INR_ADAPTER.adapter_id,
        )

        advanced_out = train_and_evaluate_advanced(
            clean_df,
            train_idx=train_idx,
            test_idx=test_idx,
            model_version=model_version,
            dataset_checksum=checksum,
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        combined_metrics = {
            "model_version": model_version,
            "trained_at_utc": now_iso,
            "baseline": baseline_out["metrics"],
            "advanced": advanced_out["metrics"] if advanced_out else {"available": False},
        }

        training_metadata = {
            "model_version": model_version,
            "trained_at_utc": now_iso,
            "dataset_source": PRIMARY_INR_ADAPTER.to_dict(),
            "dataset_source_id": source.id,
            "dataset_sha256": checksum,
            "training_config": {
                "random_seed": RANDOM_SEED,
                "test_size": TEST_SIZE,
                "gd_learning_rate": GD_DEFAULT_LR,
                "gd_max_iterations": GD_DEFAULT_ITERATIONS,
                "rf_n_estimators": 200,
                "rf_min_samples_leaf": 2,
            },
            "rows_valid": int(len(clean_df)),
        }

        registry.save_active_bundle(
            baseline_artifact=baseline_out["artifact"],
            advanced_artifact=advanced_out["artifact"] if advanced_out else None,
            combined_metrics=combined_metrics,
            training_metadata=training_metadata,
            loss_history=baseline_out["loss_history"],
        )

        # Persist TrainingRun & ModelVersion rows inside SQLAlchemy DB
        ols_m = baseline_out["metrics"]["ols"]
        gd_m = baseline_out["metrics"]["gradient_descent"]

        # Deactivate prior versions before marking the newly trained versions active
        db.execute(update(ModelVersion).values(is_active=False))

        ols_run = TrainingRun(
            model_type="scipy_ols",
            dataset_source_id=source.id,
            dataset_checksum=checksum,
            records_used=len(clean_df),
            records_rejected=0,
            train_size=len(train_idx),
            test_size=len(test_idx),
            configuration={"solver": "scipy.linalg.lstsq", "seed": RANDOM_SEED},
            metrics=ols_m["held_out_test"],
            coefficients=ols_m["deploy_summary"]["raw_coefficients"],
            convergence_status="analytical_exact",
            training_duration=ols_m["training_time_ms"],
        )
        gd_run = TrainingRun(
            model_type="numpy_gd",
            dataset_source_id=source.id,
            dataset_checksum=checksum,
            records_used=len(clean_df),
            records_rejected=0,
            train_size=len(train_idx),
            test_size=len(test_idx),
            configuration={"learning_rate": GD_DEFAULT_LR, "max_iterations": GD_DEFAULT_ITERATIONS, "seed": RANDOM_SEED},
            metrics=gd_m["held_out_test"],
            coefficients=gd_m["deploy_summary"]["raw_coefficients"],
            convergence_status=gd_m["deploy_summary"]["stop_reason"],
            training_duration=gd_m["training_time_ms"],
        )
        db.add_all([ols_run, gd_run])
        db.flush()

        db.add_all(
            [
                ModelVersion(
                    model_name="SciPy Ordinary Least Squares",
                    model_type="scipy_ols",
                    version=model_version,
                    artifact_path=str(BASELINE_MODEL_PATH.relative_to(BACKEND_ROOT)),
                    dataset_checksum=checksum,
                    training_run_id=ols_run.id,
                    mae=ols_m["held_out_test"]["mae"],
                    rmse=ols_m["held_out_test"]["rmse"],
                    r2=ols_m["held_out_test"]["r2"],
                    is_active=True,
                ),
                ModelVersion(
                    model_name="NumPy Manual Gradient Descent",
                    model_type="numpy_gd",
                    version=model_version,
                    artifact_path=str(BASELINE_MODEL_PATH.relative_to(BACKEND_ROOT)),
                    dataset_checksum=checksum,
                    training_run_id=gd_run.id,
                    mae=gd_m["held_out_test"]["mae"],
                    rmse=gd_m["held_out_test"]["rmse"],
                    r2=gd_m["held_out_test"]["r2"],
                    is_active=True,
                ),
            ]
        )

        if advanced_out is not None:
            adv_m = advanced_out["metrics"]
            rf_run = TrainingRun(
                model_type="random_forest",
                dataset_source_id=source.id,
                dataset_checksum=checksum,
                records_used=len(clean_df),
                records_rejected=0,
                train_size=len(train_idx),
                test_size=len(test_idx),
                configuration={"n_estimators": 200, "min_samples_leaf": 2, "seed": RANDOM_SEED},
                metrics=adv_m["held_out_test"],
                coefficients={"top_importances": adv_m["gini_feature_importance"][:6]},
                convergence_status="forest_fitted",
                training_duration=adv_m["training_time_ms"],
            )
            db.add(rf_run)
            db.flush()
            db.add(
                ModelVersion(
                    model_name="Scikit-learn RandomForestRegressor",
                    model_type="random_forest",
                    version=model_version,
                    artifact_path=str(ADVANCED_MODEL_PATH.relative_to(BACKEND_ROOT)),
                    dataset_checksum=checksum,
                    training_run_id=rf_run.id,
                    mae=adv_m["held_out_test"]["mae"],
                    rmse=adv_m["held_out_test"]["rmse"],
                    r2=adv_m["held_out_test"]["r2"],
                    is_active=True,
                )
            )

        db.commit()
        return combined_metrics
    finally:
        db.close()


if __name__ == "__main__":
    summary = train_all()
    print(
        json.dumps(
            {
                "model_version": summary["model_version"],
                "ols_test": summary["baseline"]["ols"]["held_out_test"],
                "gd_test": summary["baseline"]["gradient_descent"]["held_out_test"],
                "advanced_test": summary["advanced"].get("held_out_test"),
            },
            indent=2,
        )
    )
