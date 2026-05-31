"""Runtime accessors for the currently active top-level module."""

from __future__ import annotations

from modules.app_registry import DEFAULT_MODULE_ID, ApplicationModule, get_module


_active_module_id = DEFAULT_MODULE_ID


def set_active_module(module_id: str) -> ApplicationModule:
    """Persist the active module in process memory and return it."""
    global _active_module_id
    _active_module_id = module_id
    return get_module(module_id)


def get_active_module_id() -> str:
    """Return the current active module id."""
    return _active_module_id


def get_active_module() -> ApplicationModule:
    """Return the current active module metadata."""
    return get_module(_active_module_id)
