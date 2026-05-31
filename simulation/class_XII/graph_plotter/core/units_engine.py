from __future__ import annotations

from dataclasses import dataclass, field

import sympy as sp
from sympy.physics.units import (
    ampere,
    joule,
    kelvin,
    kilogram,
    meter,
    newton,
    radian,
    second,
    watt,
)


@dataclass(slots=True)
class UnitsValidationResult:
    valid: bool
    message: str


@dataclass(slots=True)
class UnitsEngine:
    definitions: dict[str, sp.Expr] = field(
        default_factory=lambda: {
            "m": meter,
            "s": second,
            "kg": kilogram,
            "A": ampere,
            "K": kelvin,
            "rad": radian,
            "N": newton,
            "J": joule,
            "W": watt,
        }
    )

    def register_unit(self, name: str, definition: sp.Expr) -> None:
        self.definitions[name] = definition

    def attach(self, variable_name: str, unit_name: str, assignments: dict[str, str]) -> None:
        if unit_name not in self.definitions:
            raise ValueError(f"Unknown unit '{unit_name}'.")
        assignments[variable_name] = unit_name

    def validate_expression(self, expression: sp.Expr, assignments: dict[str, str]) -> UnitsValidationResult:
        unknown = [symbol.name for symbol in expression.free_symbols if symbol.name not in assignments]
        if unknown:
            return UnitsValidationResult(False, f"Missing units for: {', '.join(sorted(unknown))}")
        return UnitsValidationResult(True, "Units available for all referenced symbols.")


units_engine = UnitsEngine()


__all__ = ["UnitsEngine", "UnitsValidationResult", "units_engine"]
