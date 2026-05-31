from __future__ import annotations

from typing import Sequence

import sympy as sp


class TransformationEngine:
    def simplify_expression(self, expression: sp.Expr) -> sp.Expr:
        return sp.simplify(expression)

    def convert_to_polar(self, x_expression: sp.Expr, y_expression: sp.Expr) -> tuple[sp.Expr, sp.Expr]:
        radius = sp.simplify(sp.sqrt(x_expression**2 + y_expression**2))
        angle = sp.simplify(sp.atan2(y_expression, x_expression))
        return radius, angle

    def convert_to_matrix_form(
        self,
        equations: Sequence[sp.Eq],
        unknowns: Sequence[sp.Expr],
    ) -> tuple[sp.Matrix, sp.Matrix]:
        return sp.linear_eq_to_matrix([equation.lhs - equation.rhs for equation in equations], list(unknowns))

    def convert_to_state_space(
        self,
        equations: Sequence[sp.Eq],
        derivative_terms: Sequence[sp.Expr],
    ) -> dict[str, sp.Expr]:
        solved = sp.solve(equations, list(derivative_terms), dict=True)
        if not solved:
            raise ValueError("Unable to isolate derivatives for state-space conversion.")
        return {str(key): sp.simplify(value) for key, value in solved[0].items()}


__all__ = ["TransformationEngine"]
