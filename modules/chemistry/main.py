"""Entry point for the ChemistrY application module."""

from __future__ import annotations

from core.platform_controller import get_platform_controller


def run() -> bool:
    """
    Activate ChemistrY through the desktop controller when available.

    Falls back to starting the standalone desktop app when no in-process
    launcher is bound.
    """
    controller = get_platform_controller()
    if controller.launch_module("chemistry"):
        return True

    from main import main as start_desktop_app

    return start_desktop_app() == 0
