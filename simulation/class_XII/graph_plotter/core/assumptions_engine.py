from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import sympy as sp


@dataclass(slots=True)
class AssumptionRecord:
    name: str
    operator: str
    value: str | sp.Expr

    def describe(self) -> str:
        return f"{self.name} {self.operator} {self.value}"


class AssumptionsEngine:
    _membership_map = {
        "integer": {"integer": True},
        "integers": {"integer": True},
        "real": {"real": True},
        "reals": {"real": True},
        "complex": {"complex": True},
        "complexes": {"complex": True},
        "rational": {"rational": True},
        "rationals": {"rational": True},
    }

    def build_symbol_assumptions(
        self,
        type_name: str | None,
        records: list[AssumptionRecord],
    ) -> dict[str, bool]:
        assumptions: dict[str, bool] = {}
        if type_name == "real":
            assumptions["real"] = True
        elif type_name == "integer":
            assumptions["integer"] = True
        elif type_name == "complex":
            assumptions["complex"] = True
        elif type_name == "rational":
            assumptions["rational"] = True

        for record in records:
            if isinstance(record.value, str):
                assumptions.update(self._membership_map.get(record.value.lower(), {}))
                continue
            if record.value != 0:
                continue
            if record.operator == ">":
                assumptions["positive"] = True
            elif record.operator == ">=":
                assumptions["nonnegative"] = True
            elif record.operator == "<":
                assumptions["negative"] = True
            elif record.operator == "<=":
                assumptions["nonpositive"] = True
        return assumptions

    def to_relational(self, record: AssumptionRecord, symbol: sp.Symbol) -> sp.Rel:
        if isinstance(record.value, str):
            raise ValueError("Membership assumptions do not map to a SymPy relational.")
        if record.operator == ">":
            return symbol > record.value
        if record.operator == ">=":
            return symbol >= record.value
        if record.operator == "<":
            return symbol < record.value
        if record.operator == "<=":
            return symbol <= record.value
        if record.operator == "in":
            raise ValueError("Membership assumptions do not map to a SymPy relational.")
        raise ValueError(f"Unsupported assumption operator '{record.operator}'.")

    def normalize_membership(self, value: str) -> str:
        lower = value.lower()
        if lower not in self._membership_map:
            raise ValueError(f"Unknown assumption set '{value}'.")
        return lower

    def summarize(self, records: dict[str, list[AssumptionRecord]]) -> list[str]:
        lines: list[str] = []
        for name in sorted(records):
            for record in records[name]:
                lines.append(f"Assumption: {record.describe()}")
        return lines


__all__ = ["AssumptionRecord", "AssumptionsEngine"]
