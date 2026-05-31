from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(slots=True)
class NumericalControls:
    dt: float | None = None
    method: str = "auto"
    resolution: str = "medium"
    debug: bool = False
    selected_solution: int = 0


class OptimizationEngine:
    _resolution_points = {
        "low": 360,
        "medium": 720,
        "high": 1440,
    }

    def choose_method(self, problem_type: str, controls: NumericalControls, *, system_size: int = 1) -> str:
        requested = controls.method.lower()
        if requested != "auto":
            mapping = {
                "rk4": "RK45",
                "rk45": "RK45",
                "rk23": "RK23",
                "dop853": "DOP853",
                "radau": "Radau",
                "bdf": "BDF",
            }
            return mapping.get(requested, "RK45")
        if problem_type == "stiff":
            return "Radau"
        if system_size >= 4:
            return "DOP853"
        return "RK45"

    def time_samples(self, start: float, end: float, controls: NumericalControls) -> np.ndarray:
        if controls.dt is not None and controls.dt > 0:
            span = abs(end - start)
            count = max(2, int(np.ceil(span / controls.dt)) + 1)
            return np.linspace(start, end, count, dtype=np.float64)
        count = self._resolution_points.get(controls.resolution.lower(), self._resolution_points["medium"])
        return np.linspace(start, end, count, dtype=np.float64)


__all__ = ["NumericalControls", "OptimizationEngine"]
