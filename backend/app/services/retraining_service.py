"""CSV-based validation, candidate model retraining, and controlled atomic promotion."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
from typing import Any

import pandas as pd

from app.config import GD_DEFAULT_ITERATIONS, GD_DEFAULT_LR, RANDOM_SEED, TEST_SIZE
from app.db.models import DatasetImport, ModelVersion, TrainingRun
from app.db.session import SessionLocal
from app.ml.data_loader import EXPLICIT_NA_VALUES
from app.ml.model_registry import registry
from app.ml.train_advanced import train_and_evaluate_advanced
from app.ml.train_baseline import create_reproducible_split_indices, train_and_evaluate_baseline
from app.ml.validation import validate_and_clean_dataframe


def _parse_csv_bytes(raw_bytes: bytes) -> pd.DataFrame:
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    text = raw_bytes.decode("utf-8-sig")
    return pd.read_csv(io.StringIO(text), keep_default_na=False, na_values=EXPLICIT_NA_VALUES)


def validate_uploaded_csv(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    if not filename.lower().endswith(".csv"):
        return {
            "filename": filename,
            "is_valid": False,
            "errors": ["Only .csv files are accepted."],
            "report": {},
        }
    try:
        df = _parse_csv_bytes(raw_bytes)
    except Exception as exc:
        return {
            "filename": filename,
            "is_valid": False,
            "errors": [f"Failed to parse CSV: {exc}"],
            "report": {},
        }

    result = validate_and_clean_dataframe(df, save_cleaned_path=None)
    return {
        "filename": filename,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "is_valid": result.is_valid,
        "errors": result.errors,
        "report": result.report,
    }


def train_candidate_from_csv(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """Train isolated candidate models from uploaded CSV without overwriting active artifacts."""
    if not filename.lower().endswith(".csv"):
        raise ValueError("Only .csv files are accepted for retraining.")

    df = _parse_csv_bytes(raw_bytes)
    validation = validate_and_clean_dataframe(df, save_cleaned_path=None)
    if not validation.is_valid:
        raise ValueError("Uploaded CSV failed validation: " + "; ".join(validation.errors))

    clean_df = validation.cleaned_df
    checksum = hashlib.sha256(raw_bytes).hexdigest()
    now = datetime.now(timezone.utc)
    candidate_id = f"cand_{now.strftime('%Y%m%dT%H%M%SZ')}_{checksum[:8]}"
    model_version = f"v-cand-{now.strftime('%Y%m%d-%H%M%S')}"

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
        dataset_source=f"uploaded:{filename}",
    )

    advanced_out = train_and_evaluate_advanced(
        clean_df,
        train_idx=train_idx,
        test_idx=test_idx,
        model_version=model_version,
        dataset_checksum=checksum,
    )

    combined_metrics = {
        "model_version": model_version,
        "trained_at_utc": now.isoformat(),
        "baseline": baseline_out["metrics"],
        "advanced": advanced_out["metrics"] if advanced_out else {"available": False},
    }

    training_metadata = {
        "model_version": model_version,
        "candidate_id": candidate_id,
        "trained_at_utc": now.isoformat(),
        "dataset_source": {"source_name": f"Uploaded CSV ({filename})", "currency": "INR"},
        "dataset_sha256": checksum,
        "rows_original": validation.report["original_rows"],
        "rows_valid": validation.report["valid_rows"],
        "rows_rejected": validation.report["rejected_rows"],
    }

    # Store candidate in registry memory (does NOT overwrite active production models!)
    registry.candidates[candidate_id] = {
        "candidate_id": candidate_id,
        "model_version": model_version,
        "baseline_artifact": baseline_out["artifact"],
        "advanced_artifact": advanced_out["artifact"] if advanced_out else None,
        "combined_metrics": combined_metrics,
        "training_metadata": training_metadata,
        "loss_history": baseline_out["loss_history"],
        "quality_report": validation.report,
    }

    active_metrics = registry.model_metrics or {}
    active_ols = active_metrics.get("baseline", {}).get("ols", {}).get("held_out_test")
    cand_ols = baseline_out["metrics"]["ols"]["held_out_test"]
    cand_gd = baseline_out["metrics"]["gradient_descent"]["held_out_test"]

    with SessionLocal() as db:
        db.add(
            DatasetImport(
                source_id=None,
                original_filename=filename,
                records_received=validation.report["original_rows"],
                records_valid=validation.report["valid_rows"],
                records_rejected=validation.report["rejected_rows"],
                validation_report=validation.report,
                import_status="candidate_trained",
            )
        )
        run = TrainingRun(
            model_type="candidate_bundle",
            dataset_source_id=None,
            dataset_checksum=checksum,
            records_used=validation.report["valid_rows"],
            records_rejected=validation.report["rejected_rows"],
            train_size=len(train_idx),
            test_size=len(test_idx),
            configuration={"learning_rate": GD_DEFAULT_LR, "max_iterations": GD_DEFAULT_ITERATIONS},
            metrics={"ols": cand_ols, "gd": cand_gd},
            coefficients=baseline_out["metrics"]["ols"]["deploy_summary"]["raw_coefficients"],
            convergence_status=baseline_out["metrics"]["gradient_descent"]["deploy_summary"]["stop_reason"],
            training_duration=baseline_out["metrics"]["gradient_descent"]["training_time_ms"],
        )
        db.add(run)
        db.flush()
        db.add(
            ModelVersion(
                model_name=f"Candidate SciPy OLS ({filename})",
                model_type="scipy_ols",
                version=model_version,
                artifact_path="memory:pending_promotion",
                dataset_checksum=checksum,
                training_run_id=run.id,
                mae=cand_ols["mae"],
                rmse=cand_ols["rmse"],
                r2=cand_ols["r2"],
                is_active=False,
            )
        )
        db.commit()

    registry.append_training_history(
        {
            "run_id": candidate_id,
            "model_version": model_version,
            "status": "candidate_pending_promotion",
            "source": filename,
            "trained_at_utc": now.isoformat(),
            "rows_used": validation.report["valid_rows"],
            "ols_test_mae": cand_ols["mae"],
            "ols_test_r2": cand_ols["r2"],
            "gd_test_mae": baseline_out["metrics"]["gradient_descent"]["held_out_test"]["mae"],
            "gd_test_r2": baseline_out["metrics"]["gradient_descent"]["held_out_test"]["r2"],
            "advanced_test_mae": (
                advanced_out["metrics"]["held_out_test"]["mae"] if advanced_out else None
            ),
            "advanced_test_r2": (
                advanced_out["metrics"]["held_out_test"]["r2"] if advanced_out else None
            ),
        }
    )

    return {
        "candidate_id": candidate_id,
        "model_version": model_version,
        "promoted": False,
        "message": "Candidate models trained and validated. Active models were NOT overwritten; call promote to activate.",
        "quality_report": validation.report,
        "candidate_metrics": {
            "ols_test": cand_ols,
            "gd_test": baseline_out["metrics"]["gradient_descent"]["held_out_test"],
            "advanced_test": advanced_out["metrics"]["held_out_test"] if advanced_out else None,
        },
        "active_comparison": {
            "active_ols_test": active_ols,
            "mae_delta_inr": (
                round(cand_ols["mae"] - active_ols["mae"], 2) if active_ols else None
            ),
        },
    }


def promote_candidate(candidate_id: str) -> dict[str, Any]:
    cand = registry.candidates.get(candidate_id)
    if cand is None:
        raise KeyError(f"Candidate '{candidate_id}' not found.")

    registry.save_active_bundle(
        baseline_artifact=cand["baseline_artifact"],
        advanced_artifact=cand["advanced_artifact"],
        combined_metrics=cand["combined_metrics"],
        training_metadata=cand["training_metadata"],
        loss_history=cand["loss_history"],
        quality_report=cand["quality_report"],
    )

    registry.append_training_history(
        {
            "run_id": f"promote_{candidate_id}",
            "model_version": cand["model_version"],
            "status": "promoted_active",
            "trained_at_utc": datetime.now(timezone.utc).isoformat(),
            "rows_used": cand["quality_report"]["valid_rows"],
            "ols_test_mae": cand["combined_metrics"]["baseline"]["ols"]["held_out_test"]["mae"],
            "ols_test_r2": cand["combined_metrics"]["baseline"]["ols"]["held_out_test"]["r2"],
        }
    )

    return {
        "promoted": True,
        "candidate_id": candidate_id,
        "active_model_version": cand["model_version"],
    }
