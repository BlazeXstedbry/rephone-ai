"""Artifact loading, caching, atomic promotion, and training history registry."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import joblib

from app.config import (
    ADVANCED_MODEL_PATH,
    ARTIFACTS_DIR,
    BASELINE_MODEL_PATH,
    DATASET_METADATA_PATH,
    LOSS_HISTORY_PATH,
    METADATA_DIR,
    METRICS_DIR,
    METRICS_PATH,
    MODELS_DIR,
    PRIMARY_CLEAN_CSV,
    QUALITY_REPORT_PATH,
    TRAINING_HISTORY_PATH,
    TRAINING_METADATA_PATH,
)

TMP_ARTIFACTS_DIR = Path("/tmp/rephone_artifacts")


def _tmp_override_path(bundled_path: Path) -> Path:
    try:
        rel = bundled_path.relative_to(ARTIFACTS_DIR)
        return TMP_ARTIFACTS_DIR / rel
    except ValueError:
        return TMP_ARTIFACTS_DIR / bundled_path.name


def _resolve_read_path(bundled_path: Path) -> Path:
    if os.getenv("VERCEL"):
        candidate = _tmp_override_path(bundled_path)
        if candidate.is_file():
            return candidate
    return bundled_path


def _resolve_write_path(bundled_path: Path) -> Path:
    if os.getenv("VERCEL"):
        return _tmp_override_path(bundled_path)
    return bundled_path


def atomic_write_json(path: Path, payload: dict[str, Any] | list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def atomic_dump_joblib(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    joblib.dump(obj, tmp)
    os.replace(tmp, path)


class ModelRegistry:
    """In-memory holder for persisted model artifacts loaded once at FastAPI startup."""

    def __init__(self) -> None:
        self.baseline_artifact: dict[str, Any] | None = None
        self.advanced_artifact: dict[str, Any] | None = None
        self.model_metrics: dict[str, Any] | None = None
        self.training_metadata: dict[str, Any] | None = None
        self.dataset_metadata: dict[str, Any] | None = None
        self.loss_history: dict[str, Any] | None = None
        self.quality_report: dict[str, Any] | None = None
        self.candidates: dict[str, dict[str, Any]] = {}

    def load_all(self) -> None:
        base_path = _resolve_read_path(BASELINE_MODEL_PATH)
        adv_path = _resolve_read_path(ADVANCED_MODEL_PATH)
        self.baseline_artifact = None
        if base_path.is_file():
            try:
                self.baseline_artifact = joblib.load(base_path)
            except Exception:
                self.baseline_artifact = None

        self.advanced_artifact = None
        if adv_path.is_file():
            try:
                self.advanced_artifact = joblib.load(adv_path)
            except Exception:
                self.advanced_artifact = None

        self.model_metrics = self._read_json(_resolve_read_path(METRICS_PATH))
        self.training_metadata = self._read_json(_resolve_read_path(TRAINING_METADATA_PATH))
        self.dataset_metadata = self._read_json(_resolve_read_path(DATASET_METADATA_PATH))
        self.loss_history = self._read_json(_resolve_read_path(LOSS_HISTORY_PATH))
        self.quality_report = self._read_json(_resolve_read_path(QUALITY_REPORT_PATH))

        if (self.baseline_artifact is None or self.advanced_artifact is None) and PRIMARY_CLEAN_CSV.is_file():
            self._rebuild_in_memory_fallback()

    def _rebuild_in_memory_fallback(self) -> None:
        """Rebuild baseline/advanced artifacts in-memory when bundled pickles fail across Python runtimes."""
        import pandas as pd
        from app.ml.train_advanced import train_and_evaluate_advanced
        from app.ml.train_baseline import create_reproducible_split_indices, train_and_evaluate_baseline

        df = pd.read_csv(PRIMARY_CLEAN_CSV)
        train_idx, test_idx = create_reproducible_split_indices(len(df))
        if self.baseline_artifact is None:
            base_res = train_and_evaluate_baseline(df, train_idx, test_idx)
            self.baseline_artifact = base_res["artifact"]
            if self.loss_history is None:
                self.loss_history = base_res["loss_history"]
        if self.advanced_artifact is None:
            adv_res = train_and_evaluate_advanced(df, train_idx, test_idx)
            if adv_res is not None:
                self.advanced_artifact = adv_res["artifact"]

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any] | None:
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def get_training_history(self) -> list[dict[str, Any]]:
        history_path = _resolve_read_path(TRAINING_HISTORY_PATH)
        if not history_path.is_file():
            return []
        data = json.loads(history_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []

    def append_training_history(self, entry: dict[str, Any]) -> list[dict[str, Any]]:
        history = self.get_training_history()
        history.append(entry)
        atomic_write_json(_resolve_write_path(TRAINING_HISTORY_PATH), history)
        return history

    def save_active_bundle(
        self,
        baseline_artifact: dict[str, Any],
        advanced_artifact: dict[str, Any] | None,
        combined_metrics: dict[str, Any],
        training_metadata: dict[str, Any],
        loss_history: dict[str, Any],
        quality_report: dict[str, Any] | None = None,
    ) -> None:
        if not os.getenv("VERCEL"):
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            METRICS_DIR.mkdir(parents=True, exist_ok=True)
            METADATA_DIR.mkdir(parents=True, exist_ok=True)

        atomic_dump_joblib(_resolve_write_path(BASELINE_MODEL_PATH), baseline_artifact)
        if advanced_artifact is not None:
            atomic_dump_joblib(_resolve_write_path(ADVANCED_MODEL_PATH), advanced_artifact)
        atomic_write_json(_resolve_write_path(METRICS_PATH), combined_metrics)
        atomic_write_json(_resolve_write_path(TRAINING_METADATA_PATH), training_metadata)
        atomic_write_json(_resolve_write_path(LOSS_HISTORY_PATH), loss_history)
        if quality_report is not None:
            atomic_write_json(_resolve_write_path(QUALITY_REPORT_PATH), quality_report)

        self.load_all()

    def health_status(self) -> dict[str, Any]:
        return {
            "primary_cleaned_csv_exists": PRIMARY_CLEAN_CSV.is_file(),
            "baseline_model_loaded": self.baseline_artifact is not None,
            "advanced_model_loaded": self.advanced_artifact is not None,
            "metrics_loaded": self.model_metrics is not None,
            "active_model_version": (
                self.baseline_artifact.get("model_version")
                if self.baseline_artifact
                else None
            ),
        }


registry = ModelRegistry()
