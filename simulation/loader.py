
"""
simulation/loader.py
=====================
Discovers and dynamically loads simulation plugin packages from the file system.

Convention followed by every simulation plugin
-----------------------------------------------
simulation/
    classical_mechanics/
        pendulum/
            __init__.py   <- must call registry.register(SimulationMeta(...))
            widget.py     <- exports SimulationWidget(QWidget)

The loader imports each ``__init__.py``; the side-effect registers the simulation in the shared registry.
"""

from core.theme_manager import ThemeManager
from core.design_system import DS

import importlib.util
import logging
import traceback
from pathlib import Path

from core.simulation_registry import SimulationRegistry

log = logging.getLogger("ChemistrY.loader")


class SimulationLoader:
    """
    Walks *plugin_root*, imports every ``__init__.py``, and delegates
    self-registration to each plugin's module-level side effects.
    """

    def __init__(
        self,
        registry: SimulationRegistry,
        plugin_root: Path,
    ) -> None:
        self._registry    = registry

        from core.simulation_registry import SimulationRegistry

        log = logging.getLogger("ChemistrY.loader")
        self._plugin_root = plugin_root

    def discover(self) -> int:
        """
        Walk *plugin_root*, import every ``__init__.py``, and return the
        number of new simulation found.
        """
        if not self._plugin_root.exists():
            log.info(
                "Plugin root '%s' not found â€” running with no simulation.",
                self._plugin_root,
            )
            return 0

        before = self._registry.count()

        for init_file in sorted(self._plugin_root.rglob("__init__.py")):
            module_path = str(init_file)
            module_name = (
                init_file
                .relative_to(self._plugin_root.parent)
                .with_suffix("")
                .as_posix()
                .replace("/", ".")
            )
            try:
                spec = importlib.util.spec_from_file_location(
                    module_name, module_path
                )
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    # Inject registry so the plugin can self-register
                    mod.__dict__["_registry"] = self._registry  # type: ignore[attr-defined]
                    spec.loader.exec_module(mod)                 # type: ignore[union-attr]
            except Exception:
                log.error(
                    "Failed to load plugin '%s':\n%s",
                    module_path,
                    traceback.format_exc(),
                )

        discovered = self._registry.count() - before
        log.info(
            "Discovery complete â€” %d new simulation(s) loaded.", discovered
        )
        return discovered



def _on_theme_changed(self, mode):
    self.update()

