"""Model 1: Analytical Ordinary Least Squares using scipy.linalg.lstsq."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import numpy as np
from scipy.linalg import lstsq

from app.ml.preprocessing import (
    StandardizationParams,
    format_equation_string,
    recover_raw_coefficients,
)


@dataclass
class SciPyOLSModel:
    """Analytical OLS solver built strictly on scipy.linalg.lstsq."""

    theta_scaled: np.ndarray
    scaler: StandardizationParams
    raw_coefficients: dict[str, float]
    singular_values: list[float]
    numerical_rank: int
    condition_number: float
    training_time_ms: float
    residual_sum_of_squares_scaled: float

    def predict(self, X: np.ndarray) -> np.ndarray:
        X_design = self.scaler.build_design_matrix(X)
        y_scaled_pred = X_design @ self.theta_scaled
        return self.scaler.inverse_transform_y(y_scaled_pred)

    def predict_single(self, age_years: float, storage_gb: float) -> float:
        X = np.array([[float(age_years), float(storage_gb)]], dtype=np.float64)
        return float(self.predict(X)[0])

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "algorithm": "SciPy Ordinary Least Squares (scipy.linalg.lstsq)",
            "theta_scaled": [float(v) for v in self.theta_scaled],
            "raw_coefficients": self.raw_coefficients,
            "equation": format_equation_string(self.raw_coefficients),
            "singular_values": self.singular_values,
            "numerical_rank": self.numerical_rank,
            "condition_number": self.condition_number,
            "training_time_ms": self.training_time_ms,
            "residual_sum_of_squares_scaled": self.residual_sum_of_squares_scaled,
        }


def fit_scipy_ols(
    X_train: np.ndarray,
    y_train: np.ndarray,
    scaler: StandardizationParams,
) -> SciPyOLSModel:
    """Fit standardized OLS via scipy.linalg.lstsq without inverting X^T X."""
    t0 = time.perf_counter()

    X_design = scaler.build_design_matrix(X_train)
    y_scaled = scaler.transform_y(y_train)

    theta_scaled, residuals, rank, singular_vals = lstsq(X_design, y_scaled)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    if not np.all(np.isfinite(theta_scaled)):
        raise RuntimeError("SciPy lstsq produced non-finite parameters.")

    s_vals = [float(v) for v in singular_vals]
    cond = float(s_vals[0] / s_vals[-1]) if s_vals and s_vals[-1] > 0 else float("inf")

    res_arr = np.asarray(residuals, dtype=np.float64).reshape(-1)
    if res_arr.size > 0 and np.isfinite(res_arr[0]):
        rss_scaled = float(res_arr[0])
    else:
        err = X_design @ theta_scaled - y_scaled
        rss_scaled = float(np.sum(err ** 2))

    raw_coeffs = recover_raw_coefficients(theta_scaled, scaler)

    return SciPyOLSModel(
        theta_scaled=np.asarray(theta_scaled, dtype=np.float64),
        scaler=scaler,
        raw_coefficients=raw_coeffs,
        singular_values=s_vals,
        numerical_rank=int(rank),
        condition_number=cond,
        training_time_ms=round(elapsed_ms, 4),
        residual_sum_of_squares_scaled=rss_scaled,
    )
