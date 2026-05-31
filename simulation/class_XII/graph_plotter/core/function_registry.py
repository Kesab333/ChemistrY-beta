from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import sympy as sp
from scipy import constants as scipy_constants

from .plugin_system import plugin_system


TYPE_NAMES = {"integer", "real", "complex", "rational"}
NUMERICAL_SETTING_NAMES = {"dt", "method", "resolution", "debug", "solution"}
COMMAND_NAMES = {
    "plot",
    "simulate",
    "solve",
    "find",
    "analyze",
    "stop",
    "detect",
    "convert",
    "simplify",
    "export",
    "load",
    "fit",
    "compare",
}
KEYWORDS = COMMAND_NAMES | TYPE_NAMES | {
    "in",
    "of",
    "part",
    "to",
    "when",
    "crosses",
    "parametric",
    "surface",
    "implicit",
    "color",
    "vector",
    "field",
    "phase",
    "space",
    "first",
    "second",
    "third",
    "fourth",
    "real",
    "imaginary",
    "magnitude",
    "derivative",
    "integral",
    "roots",
    "extrema",
    "period",
    "system",
    "polar",
    "matrix",
    "form",
    "state",
    "expression",
    "integers",
    "reals",
    "complexes",
    "rationals",
    "unit",
    "data",
    "curve",
}

GLOBAL_CONSTANTS: dict[str, sp.Expr] = {
    "pi": sp.pi,
    "e": sp.E,
    "i": sp.I,
    "c": sp.Float(scipy_constants.c),
    "hbar": sp.Float(scipy_constants.hbar),
    "G": sp.Float(scipy_constants.G),
}

DEFAULT_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "sec": sp.sec,
    "csc": sp.csc,
    "cot": sp.cot,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "asec": sp.asec,
    "acsc": sp.acsc,
    "acot": sp.acot,
    "sinh": sp.sinh,
    "cosh": sp.cosh,
    "tanh": sp.tanh,
    "sech": sp.sech,
    "csch": sp.csch,
    "coth": sp.coth,
    "asinh": sp.asinh,
    "acosh": sp.acosh,
    "atanh": sp.atanh,
    "asech": sp.asech,
    "acsch": sp.acsch,
    "acoth": sp.acoth,
    "log": sp.log,
    "ln": sp.log,
    "exp": sp.exp,
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
    "arg": sp.arg,
    "re": sp.re,
    "im": sp.im,
    "conj": sp.conjugate,
}


@dataclass(slots=True)
class FunctionRegistry:
    constants: dict[str, sp.Expr] = field(default_factory=lambda: GLOBAL_CONSTANTS.copy())
    _functions: dict[str, Callable[..., Any]] = field(default_factory=lambda: DEFAULT_FUNCTIONS.copy())

    def register_function(self, name: str, implementation: Callable[..., Any], *aliases: str) -> None:
        self._functions[name] = implementation
        for alias in aliases:
            self._functions[alias] = implementation

    def resolve_function(self, name: str) -> Callable[..., Any] | None:
        plugin_functions = plugin_system.function_map()
        if name in plugin_functions:
            return plugin_functions[name]
        return self._functions.get(name)

    def function_names(self) -> tuple[str, ...]:
        names = set(self._functions)
        names.update(plugin_system.function_map())
        return tuple(sorted(names))

    def function_map(self) -> dict[str, Callable[..., Any]]:
        merged = self._functions.copy()
        merged.update(plugin_system.function_map())
        return merged


function_registry = FunctionRegistry()


__all__ = [
    "COMMAND_NAMES",
    "DEFAULT_FUNCTIONS",
    "GLOBAL_CONSTANTS",
    "KEYWORDS",
    "NUMERICAL_SETTING_NAMES",
    "TYPE_NAMES",
    "FunctionRegistry",
    "function_registry",
]
