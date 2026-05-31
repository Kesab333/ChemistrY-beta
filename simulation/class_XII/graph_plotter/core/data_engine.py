from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit


@dataclass(slots=True)
class DataSeries:
    x: np.ndarray
    y: np.ndarray
    label: str = "data"


@dataclass(slots=True)
class CurveFitResult:
    parameters: np.ndarray
    covariance: np.ndarray
    fitted_y: np.ndarray


class DataEngine:
    def load_csv(self, path: str | Path, *, delimiter: str = ",", skip_header: int = 0) -> DataSeries:
        data = np.genfromtxt(Path(path), delimiter=delimiter, skip_header=skip_header)
        if data.ndim != 2 or data.shape[1] < 2:
            raise ValueError("CSV data must have at least two columns.")
        return DataSeries(
            x=np.asarray(data[:, 0], dtype=np.float64),
            y=np.asarray(data[:, 1], dtype=np.float64),
            label=Path(path).stem,
        )

    def fit_curve(self, series: DataSeries, model, initial_guess=None) -> CurveFitResult:
        parameters, covariance = curve_fit(model, series.x, series.y, p0=initial_guess)
        fitted_y = np.asarray(model(series.x, *parameters), dtype=np.float64)
        return CurveFitResult(parameters=parameters, covariance=covariance, fitted_y=fitted_y)

    def compare(self, series: DataSeries, model_values: np.ndarray) -> dict[str, float]:
        residual = np.asarray(series.y - model_values, dtype=np.float64)
        return {
            "rmse": float(np.sqrt(np.mean(residual**2))),
            "mae": float(np.mean(np.abs(residual))),
        }


__all__ = ["CurveFitResult", "DataEngine", "DataSeries"]
