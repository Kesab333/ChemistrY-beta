"""Application module registry package."""

from .app_registry import (
    ApplicationModule,
    DEFAULT_MODULE_ID,
    get_enabled_modules,
    get_module,
)

__all__ = [
    "ApplicationModule",
    "DEFAULT_MODULE_ID",
    "get_enabled_modules",
    "get_module",
]
