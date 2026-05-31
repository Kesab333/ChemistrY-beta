from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import sympy as sp
from sympy.calculus.util import periodicity
from sympy.core.function import AppliedUndef


@dataclass(slots=True)
class AnalysisReport:
    classification: str
    order: int | None = None
    roots: list[str] = field(default_factory=list)
    extrema: list[str] = field(default_factory=list)
    symmetry: str | None = None
    periodicity: str | None = None
    notes: list[str] = field(default_factory=list)

    def summary_lines(self) -> list[str]:
        lines = [f"Analysis: {self.classification}"]
        if self.order is not None:
            lines.append(f"Order: {self.order}")
        if self.symmetry:
            lines.append(f"Symmetry: {self.symmetry}")
        if self.periodicity:
            lines.append(f"Periodicity: {self.periodicity}")
        if self.roots:
            lines.append(f"Roots: {', '.join(self.roots)}")
        if self.extrema:
            lines.append(f"Extrema: {', '.join(self.extrema)}")
        lines.extend(self.notes)
        return lines


class AnalysisEngine:
    def classify_equations(self, equations: Sequence[sp.Eq]) -> AnalysisReport:
        if not equations:
            return AnalysisReport(classification="expression")

        derivative_atoms = sorted(
            {derivative for equation in equations for derivative in equation.atoms(sp.Derivative)},
            key=str,
        )
        if derivative_atoms:
            variables = {symbol.name for derivative in derivative_atoms for symbol in derivative.variables}
            order = max(
                sum(multiplicity for _, multiplicity in derivative.variable_count)
                for derivative in derivative_atoms
            )
            if len(variables) > 1:
                return AnalysisReport(classification="pde", order=order)
            if len(equations) > 1:
                return AnalysisReport(classification="system", order=order)
            return AnalysisReport(classification="ode", order=order)

        residuals = [sp.simplify(equation.lhs - equation.rhs) for equation in equations]
        if len(residuals) > 1:
            if all(expression.is_polynomial() for expression in residuals):
                return AnalysisReport(classification="system")
            if any(self._is_transcendental(expression) for expression in residuals):
                return AnalysisReport(classification="system", notes=["Includes transcendental terms."])
            return AnalysisReport(classification="system")

        expression = residuals[0]
        if expression.is_polynomial():
            return AnalysisReport(classification="polynomial")
        if self._is_transcendental(expression):
            return AnalysisReport(classification="transcendental")
        return AnalysisReport(classification="algebraic")

    def analyze_expression(
        self,
        expression: sp.Expr,
        variable: sp.Symbol,
        *,
        include_roots: bool = True,
        include_extrema: bool = True,
        include_periodicity: bool = True,
        include_symmetry: bool = True,
    ) -> AnalysisReport:
        if expression.is_polynomial(variable):
            report = AnalysisReport(classification="polynomial")
        elif self._is_transcendental(expression):
            report = AnalysisReport(classification="transcendental")
        else:
            report = AnalysisReport(classification="expression")

        if include_symmetry:
            report.symmetry = self._symmetry(expression, variable)
        if include_periodicity:
            report.periodicity = self._periodicity(expression, variable)
        if include_roots:
            report.roots = self._roots(expression, variable)
        if include_extrema:
            report.extrema = self._extrema(expression, variable)
        return report

    def _roots(self, expression: sp.Expr, variable: sp.Symbol) -> list[str]:
        try:
            solution_set = sp.solveset(sp.Eq(expression, 0), variable, domain=sp.S.Reals)
            if isinstance(solution_set, sp.FiniteSet):
                return [str(sp.simplify(item)) for item in sorted(solution_set, key=lambda item: float(sp.N(item)))]
        except Exception:
            pass
        try:
            if expression.is_polynomial(variable):
                return [str(root) for root in sp.nroots(expression)]
        except Exception:
            pass
        return []

    def _extrema(self, expression: sp.Expr, variable: sp.Symbol) -> list[str]:
        if not expression.is_polynomial(variable):
            return []
        try:
            derivative = sp.diff(expression, variable)
            critical = sp.solveset(sp.Eq(derivative, 0), variable, domain=sp.S.Reals)
            if not isinstance(critical, sp.FiniteSet):
                return []
            second = sp.diff(derivative, variable)
            results: list[str] = []
            for item in sorted(critical, key=lambda value: float(sp.N(value))):
                curvature = sp.N(second.subs(variable, item))
                label = "min" if curvature > 0 else "max" if curvature < 0 else "flat"
                results.append(f"{label} at {sp.simplify(item)}")
            return results
        except Exception:
            return []

    def _symmetry(self, expression: sp.Expr, variable: sp.Symbol) -> str | None:
        try:
            if sp.simplify(expression.subs(variable, -variable) - expression) == 0:
                return "even"
            if sp.simplify(expression.subs(variable, -variable) + expression) == 0:
                return "odd"
        except Exception:
            return None
        return None

    def _periodicity(self, expression: sp.Expr, variable: sp.Symbol) -> str | None:
        try:
            period = periodicity(expression, variable)
        except Exception:
            return None
        if period in (None, sp.S.Zero):
            return None
        return str(sp.simplify(period))

    def _is_transcendental(self, expression: sp.Expr) -> bool:
        if expression.atoms(sp.sin, sp.cos, sp.tan, sp.log, sp.exp, sp.sinh, sp.cosh, sp.tanh):
            return True
        return bool(expression.atoms(AppliedUndef))


__all__ = ["AnalysisEngine", "AnalysisReport"]
