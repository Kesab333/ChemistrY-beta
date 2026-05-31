"""Registry of top-level application modules exposed by the desktop app."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from core.runtime_paths import resource_path
from modules.chemistry.config import CHEMISTRY_MODULE_CONFIG


DEFAULT_MODULE_ID = "chemistry"


@dataclass(frozen=True, slots=True)
class ApplicationModule:
    """Declarative metadata for a top-level desktop application."""

    id: str
    name: str
    display_name: str
    version: str
    entry_point: str
    icon: str
    license_product_code: str | None
    settings_namespace: str
    enabled: bool = True
    selector_description: str = ""
    hero_title: str = ""
    hero_subtitle: str = ""
    about_description: str = ""
    splash_tagline: str = ""
    splash_footer: str = ""
    application_info_name: str = ""
    update_service_name: str = ""
    empty_catalog_message: str = ""
    default_domains: tuple[str, ...] = field(default_factory=tuple)
    show_grade_grid: bool = True

    def resolve_icon_path(self) -> Path:
        """Return the absolute icon path for this module."""
        return resource_path(*Path(self.icon).parts)


CHEMISTRY_MODULE = ApplicationModule(**CHEMISTRY_MODULE_CONFIG)

_MODULES = {
    CHEMISTRY_MODULE.id: CHEMISTRY_MODULE,
}


def get_module(module_id: str) -> ApplicationModule:
    """Return the registered application module."""
    return _MODULES[module_id]


def get_enabled_modules() -> list[ApplicationModule]:
    """Return all enabled application modules."""
    return [module for module in _MODULES.values() if module.enabled]


__all__ = [
    "ApplicationModule",
    "CHEMISTRY_MODULE",
    "DEFAULT_MODULE_ID",
    "get_enabled_modules",
    "get_module",
]
