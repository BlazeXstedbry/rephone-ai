"""Model 2: Manual NumPy Gradient Descent without sklearn estimators."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import numpy as np

from app.ml.preprocessing import (
    StandardizationParams,
    format_equation_string,
    recover_raw_coefficients,
)


@dataclass
class NumPyGradientDescentModel:
    """Manual batch Gradient Descent linear regression implemented with NumPy."""

    theta_scaled: np.ndarray
    scaler: StandardizationParams
    raw_coefficients: dict[str, float]
    learning_rate: float
    max_iterations: int
    iterations_completed: int
    initial_loss: float
    final_loss: float
    converged: bool
    stop_reason: str
    training_time_ms: float
    loss_history: list[dict[str, float | int]]
    parameter_history: list[dict[str, float | int]] | None = None

    def predict(self, X: np.ndarray) -> np.ndarray:
        X_design = self.scaler.build_design_matrix(X)
        y_scaled_pred = X_design @ self.theta_scaled
        return self.scaler.inverse_transform_y(y_scaled_pred)

    def predict_single(self, age_years: float, storage_gb: float) -> float:
        X = np.array([[float(age_years), float(storage_gb)]], dtype=np.float64)
        return float(self.predict(X)[0])

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "algorithm": "NumPy Manual Gradient Descent",
            "theta_scaled": [float(v) for v in self.theta_scaled],
            "raw_coefficients": self.raw_coefficients,
            "equation": format_equation_string(self.raw_coefficients),
            "learning_rate": self.learning_rate,
            "max_iterations": self.max_iterations,
            "iterations_completed": self.iterations_completed,
            "initial_loss": self.initial_loss,
            "final_loss": self.final_loss,
            "converged": self.converged,
            "stop_reason": self.stop_reason,
            "training_time_ms": self.training_time_ms,
        }


def _compute_cost(X_design: np.ndarray, y_scaled: np.ndarray, theta: np.ndarray) -> float:
    m = float(X_design.shape[0])
    with np.errstate(over="ignore", invalid="ignore"):
        error = (X_design @ theta) - y_scaled
        sq = error ** 2
        if not np.all(np.isfinite(sq)):
            return float("inf")
        return float((1.0 / (2.0 * m)) * np.sum(sq))


def fit_numpy_gradient_descent(
    X_train: np.ndarray,
    y_train: np.ndarray,
    scaler: StandardizationParams,
    learning_rate: float = 0.05,
    iterations: int = 5000,
    tolerance: float = 1e-12,
    initial_theta: np.ndarray | None = None,
    max_history_points: int = 120,
) -> NumPyGradientDescentModel:
    """Train linear regression via manual NumPy Gradient Descent.

    Records post-update loss at every recorded step and checks numerical stability.
    """
    if learning_rate <= 0 or not np.isfinite(learning_rate):
        raise ValueError("learning_rate must be a positive finite number.")
    if iterations < 1:
        raise ValueError("iterations must be >= 1.")

    t0 = time.perf_counter()

    X_design = scaler.build_design_matrix(X_train)
    y_scaled = scaler.transform_y(y_train)
    m = float(X_design.shape[0])

    if initial_theta is not None:
        theta = np.asarray(initial_theta, dtype=np.float64).copy()
        if theta.shape != (3,) or not np.all(np.isfinite(theta)):
            raise ValueError("initial_theta must be a finite 3-element vector.")
    else:
        theta = np.zeros(3, dtype=np.float64)

    initial_loss = _compute_cost(X_design, y_scaled, theta)
    prev_loss = initial_loss
    full_history: list[tuple[int, float]] = [(0, initial_loss)]
    theta_snapshots: list[tuple[int, np.ndarray]] = [(0, theta.copy())]

    converged = False
    stop_reason = "max_iterations_reached"
    iters_done = 0
    final_loss = initial_loss

    for step in range(1, iterations + 1):
        with np.errstate(over="ignore", invalid="ignore"):
            y_hat = X_design @ theta
            error = y_hat - y_scaled
            gradient = (1.0 / m) * (X_design.T @ error)

        if not np.all(np.isfinite(gradient)):
            stop_reason = "non_finite_gradient_diverged"
            converged = False
            break

        with np.errstate(over="ignore", invalid="ignore"):
            new_theta = theta - learning_rate * gradient

        if not np.all(np.isfinite(new_theta)):
            stop_reason = "non_finite_parameters_diverged"
            converged = False
            break

        # Compute loss using UPDATED coefficients (new_theta)
        updated_loss = _compute_cost(X_design, y_scaled, new_theta)
        if not np.isfinite(updated_loss) or updated_loss > 1e18:
            stop_reason = "loss_overflow_diverged"
            converged = False
            break

        theta = new_theta
        iters_done = step
        final_loss = updated_loss
        full_history.append((step, updated_loss))
        theta_snapshots.append((step, theta.copy()))

        if abs(prev_loss - updated_loss) < tolerance:
            converged = True
            stop_reason = f"converged_delta_below_{tolerance:.0e}"
            break

        prev_loss = updated_loss

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Downsample history cleanly while always retaining first & last points
    if len(full_history) <= max_history_points:
        sample_indices = list(range(len(full_history)))
    else:
        idxs = np.linspace(0, len(full_history) - 1, num=max_history_points, dtype=int)
        sample_indices = sorted(set(idxs.tolist()))

    history_payload = [
        {"iteration": int(full_history[i][0]), "loss": float(full_history[i][1])}
        for i in sample_indices
    ]
    param_history_payload = []
    for i in sample_indices:
        it_num, th_vec = theta_snapshots[i]
        rc = recover_raw_coefficients(th_vec, scaler)
        param_history_payload.append(
            {
                "iteration": int(it_num),
                "b0_intercept": round(rc["b0_intercept"], 4),
                "b1_age_years": round(rc["b1_age_years"], 4),
                "b2_storage_gb": round(rc["b2_storage_gb"], 4),
            }
        )

    raw_coeffs = recover_raw_coefficients(theta, scaler)

    return NumPyGradientDescentModel(
        theta_scaled=theta,
        scaler=scaler,
        raw_coefficients=raw_coeffs,
        learning_rate=float(learning_rate),
        max_iterations=int(iterations),
        iterations_completed=int(iters_done),
        initial_loss=float(initial_loss),
        final_loss=float(final_loss),
        converged=bool(converged),
        stop_reason=stop_reason,
        training_time_ms=round(elapsed_ms, 4),
        loss_history=history_payload,
        parameter_history=param_history_payload,
    )
