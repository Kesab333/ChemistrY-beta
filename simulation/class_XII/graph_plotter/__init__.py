from __future__ import annotations

import sys
import types
from pathlib import Path


MODULE_ID = "graph_plotter"
MODULE_TITLE = "Graph Plotter and Equation Solver"
MODULE_DOMAIN = "Tools"
MODULE_DESCRIPTION = (
    "A parser-driven mathematics and physics  that tokenizes, parses, "
    "solves, and visualizes user-defined equations and scripted systems."
)
MODULE_TAGS = [
    "parser",
    "ast",
    "symbolic math",
    "numerical methods",
    "ode",
    "visualization",
    "pyqtgraph",
]

_HERE = Path(__file__).resolve().parent
_PKG_FULL = "simulation.class_XII.graph_plotter"


def _bootstrap() -> None:
    entries = [
        ("simulation", _HERE.parent.parent),
        ("simulation.class_XII", _HERE.parent),
        (_PKG_FULL, _HERE),
    ]
    for name, path in entries:
        if name in sys.modules:
            continue
        module = types.ModuleType(name)
        module.__package__ = name
        module.__path__ = [str(path)]
        module.__file__ = str(path / "__init__.py")
        module.__spec__ = None
        sys.modules[name] = module


_bootstrap()


def create():
    from simulation.class_XII.graph_plotter.widget import ChemistrYScriptLabWidget

    return ChemistrYScriptLabWidget()


__all__ = [
    "create",
    "MODULE_ID",
    "MODULE_TITLE",
    "MODULE_DOMAIN",
    "MODULE_DESCRIPTION",
    "MODULE_TAGS",
]


try:
    from core.simulation_registry import SimulationMeta

    _registry.register(  # type: ignore[name-defined]
        SimulationMeta(
            id="class_xii.graph_plotter",
            title=MODULE_TITLE,
            domain=MODULE_DOMAIN,
            description=MODULE_DESCRIPTION,
            tags=MODULE_TAGS,
            grade="Class XII",
            difficulty=4,
            factory=create,
        )
    )
except NameError:
    pass
except Exception:
    pass
