"""Shared controller for in-process module activation."""

from __future__ import annotations

from collections.abc import Callable

from core.application_context import get_active_module, set_active_module
from modules.app_registry import ApplicationModule, get_module


Launcher = Callable[[str], bool]


class PlatformController:
    """Route module activation requests into the shared desktop shell."""

    def __init__(self) -> None:
        self._launcher: Launcher | None = None

    def bind_launcher(self, launcher: Launcher) -> None:
        """Bind the shared-shell launcher callback."""
        self._launcher = launcher

    def launch_module(self, module_id: str) -> bool:
        """Activate a module through the shared shell when possible."""
        if self._launcher is None:
            set_active_module(module_id)
            return False
        return self._launcher(module_id)

    def get_active_module(self) -> ApplicationModule:
        """Return the current active module metadata."""
        return get_active_module()

    def get_module(self, module_id: str) -> ApplicationModule:
        """Return module metadata by id."""
        return get_module(module_id)


_PLATFORM_CONTROLLER = PlatformController()


def get_platform_controller() -> PlatformController:
    """Return the process-wide platform controller."""
    return _PLATFORM_CONTROLLER
