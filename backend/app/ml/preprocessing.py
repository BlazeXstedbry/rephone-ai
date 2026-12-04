"""Training-only NumPy standardization, design matrices, and raw-unit formula recovery."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

BASELINE_FEATURES = ["age_years", "storage_gb"]
BASELINE_TARGET = "estimated_resale_price_inr"


@dataclass(frozen=True)
class StandardizationParams:
    """Parameters fitted strictly on training data for zero-mean unit-variance scaling."""

    feature_names: tuple[str, str]
    x_mean: np.ndarray  # shape (2,)
    x_scale: np.ndarray  # shape (2,)
    y_mean: float
    y_scale: float

    def transform_x(self, X: np.ndarray) -> np.ndarray:
        X_arr = np.asarray(X, dtype=np.float64)
        return (X_arr - self.x_mean) / self.x_scale

    def transform_y(self, y: np.ndarray) -> np.ndarray:
        y_arr = np.asarray(y, dtype=np.float64)
        return (y_arr - self.y_mean) / self.y_scale

    def inverse_transform_y(self, y_scaled: np.ndarray) -> np.ndarray:
        return np.asarray(y_scaled, dtype=np.float64) * self.y_scale + self.y_mean

    def build_design_matrix(self, X: np.ndarray) -> np.ndarray:
        """Build X_design = [1, age_scaled, storage_scaled]."""
        X_scaled = self.transform_x(X)
        ones = np.ones((X_scaled.shape[0], 1), dtype=np.float64)
        return np.hstack([ones, X_scaled])

    def to_dict(self) -> dict[str, Any]:
        return {
            "feature_names": list(self.feature_names),
            "x_mean": [float(v) for v in self.x_mean],
            "x_scale": [float(v) for v in self.x_scale],
            "y_mean": float(self.y_mean),
            "y_scale": float(self.y_scale),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StandardizationParams":
        return cls(
            feature_names=(str(data["feature_names"][0]), str(data["feature_names"][1])),
            x_mean=np.asarray(data["x_mean"], dtype=np.float64),
            x_scale=np.asarray(data["x_scale"], dtype=np.float64),
            y_mean=float(data["y_mean"]),
            y_scale=float(data["y_scale"]),
        )


def fit_standardization(X_train: np.ndarray, y_train: np.ndarray) -> StandardizationParams:
    """Fit standardization parameters strictly on training data."""
    X_arr = np.asarray(X_train, dtype=np.float64)
    y_arr = np.asarray(y_train, dtype=np.float64)

    if X_arr.ndim != 2 or X_arr.shape[1] != 2:
        raise ValueError(f"Expected X_train shape (n, 2), got {X_arr.shape}")
    if y_arr.ndim != 1 or len(y_arr) != X_arr.shape[0]:
        raise ValueError("X_train and y_train length mismatch.")

    x_mean = np.mean(X_arr, axis=0)
    x_scale = np.std(X_arr, axis=0)
    if np.any(x_scale == 0.0) or not np.all(np.isfinite(x_scale)):
        raise ValueError("Zero or non-finite feature standard deviation in training set.")

    y_mean = float(np.mean(y_arr))
    y_scale = float(np.std(y_arr))
    if y_scale == 0.0 or not np.isfinite(y_scale):
        raise ValueError("Zero or non-finite target standard deviation in training set.")

    return StandardizationParams(
        feature_names=("age_years", "storage_gb"),
        x_mean=x_mean,
        x_scale=x_scale,
        y_mean=y_mean,
        y_scale=y_scale,
    )


def recover_raw_coefficients(
    theta_scaled: np.ndarray,
    scaler: StandardizationParams,
) -> dict[str, float]:
    """Recover original-unit equation P = b0 + b1 * Age + b2 * Storage from scaled theta."""
    theta = np.asarray(theta_scaled, dtype=np.float64)
    if theta.shape != (3,) or not np.all(np.isfinite(theta)):
        raise ValueError(f"Invalid scaled theta vector: {theta}")

    beta0, beta1, beta2 = float(theta[0]), float(theta[1]), float(theta[2])
    age_mean, storage_mean = float(scaler.x_mean[0]), float(scaler.x_mean[1])
    age_scale, storage_scale = float(scaler.x_scale[0]), float(scaler.x_scale[1])

    b1 = scaler.y_scale * beta1 / age_scale
    b2 = scaler.y_scale * beta2 / storage_scale
    b0 = scaler.y_mean + scaler.y_scale * beta0 - b1 * age_mean - b2 * storage_mean

    if not all(np.isfinite([b0, b1, b2])):
        raise ValueError("Recovered raw-unit coefficients contain non-finite values.")

    return {
        "b0_intercept": float(b0),
        "b1_age_years": float(b1),
        "b2_storage_gb": float(b2),
    }


def predict_raw_formula(X: np.ndarray, raw_coeffs: dict[str, float]) -> np.ndarray:
    """Compute predictions directly from raw-unit equation P = b0 + b1*Age + b2*Storage."""
    X_arr = np.asarray(X, dtype=np.float64)
    return (
        raw_coeffs["b0_intercept"]
        + raw_coeffs["b1_age_years"] * X_arr[:, 0]
        + raw_coeffs["b2_storage_gb"] * X_arr[:, 1]
    )


def format_equation_string(raw_coeffs: dict[str, float]) -> str:
    b0 = raw_coeffs["b0_intercept"]
    b1 = raw_coeffs["b1_age_years"]
    b2 = raw_coeffs["b2_storage_gb"]
    sign1 = "-" if b1 < 0 else "+"
    sign2 = "-" if b2 < 0 else "+"
    return f"P = {b0:,.2f} {sign1} {abs(b1):,.2f} × Age {sign2} {abs(b2):,.2f} × Storage"
