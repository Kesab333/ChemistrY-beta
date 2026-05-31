"""
Central theme controller for ChemistrY.

This wraps the design system so the rest of the app can read colours and
switch between light, dark, and system-default themes from one place.
"""

from __future__ import annotations

import logging
from typing import Callable, Dict, List, Optional

log = logging.getLogger("ChemistrY.theme_manager")

try:
    from core.design_system import DS
except ImportError:
    try:
        from ._ds_fallback import DS  # type: ignore[no-redef]
    except ImportError as exc:  # pragma: no cover - defensive bootstrap guard
        raise RuntimeError(
            "ThemeManager requires core.design_system.DS or a _ds_fallback.DS "
            "to be available on the Python path."
        ) from exc


ThemeObserver = Callable[[str], None]


def _detect_system_theme() -> str:
    """
    Resolve the OS preference to ``dark`` or ``light``.

    ``darkdetect`` is preferred when available. If it is missing, fall back to
    the current Qt palette and finally to light mode.
    """
    try:
        import darkdetect  # type: ignore

        return "dark" if darkdetect.isDark() else "light"
    except Exception:
        pass

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            apps_use_light_theme, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if int(apps_use_light_theme) else "dark"
    except Exception:
        pass

    try:
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            colour = app.palette().window().color()
            return "dark" if colour.lightness() < 128 else "light"
    except Exception:
        pass

    return "light"


class ThemeManager:
    """Class-level singleton theme controller."""

    _current_theme: str = DS.mode() if hasattr(DS, "mode") else "dark"
    _theme_preference: str = _current_theme
    _observers: List[ThemeObserver] = []
    _app_ref = None

    @classmethod
    def set_theme(cls, theme_name: str) -> str:
        """
        Switch to ``light``, ``dark``, or ``system``.

        Returns the resolved active theme (``light`` or ``dark``).
        """
        preference = theme_name.lower().strip()
        if preference not in {"light", "dark", "system"}:
            log.warning("Unknown theme preference '%s'.", theme_name)
            return cls._current_theme

        resolved = _detect_system_theme() if preference == "system" else preference
        if (
            preference == cls._theme_preference
            and resolved == cls._current_theme
            and (DS.mode() if hasattr(DS, "mode") else resolved) == resolved
        ):
            return cls._current_theme

        cls._theme_preference = preference
        cls._current_theme = resolved
        DS.set_mode(resolved)
        _refresh_theme_cache()

        try:
            import matplotlib

            matplotlib.rcParams.update(cls.matplotlib_params())
            logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
        except ImportError:
            pass

        cls._apply()
        cls._notify(resolved)
        log.info(
            "Theme switched to preference='%s', resolved='%s'.",
            preference,
            resolved,
        )
        return resolved

    @classmethod
    def toggle_theme(cls) -> str:
        """Toggle between dark and light themes."""
        next_mode = "light" if cls._current_theme == "dark" else "dark"
        return cls.set_theme(next_mode)

    @classmethod
    def refresh_system_theme(cls) -> str:
        """Re-resolve the current theme when the preference is ``system``."""
        if cls._theme_preference != "system":
            return cls._current_theme
        return cls.set_theme("system")

    @classmethod
    def current_theme(cls) -> str:
        return cls._current_theme

    @classmethod
    def theme_preference(cls) -> str:
        return cls._theme_preference

    @classmethod
    def system_theme(cls) -> str:
        return _detect_system_theme()

    @classmethod
    def is_dark(cls) -> bool:
        return cls._current_theme == "dark"

    @classmethod
    def is_light(cls) -> bool:
        return cls._current_theme == "light"

    @classmethod
    def get_colors(cls) -> Dict[str, str]:
        """Return a dictionary of all current palette colour values."""
        return {
            "BACKGROUND": DS.BACKGROUND,
            "CARD": DS.CARD,
            "SURFACE": DS.SURFACE,
            "SURFACE_RAISED": DS.SURFACE_RAISED,
            "SURFACE_OVERLAY": DS.SURFACE_OVERLAY,
            "BORDER": DS.BORDER,
            "BORDER_FOCUS": DS.BORDER_FOCUS,
            "BORDER_SUBTLE": DS.BORDER_SUBTLE,
            "TEXT": DS.TEXT,
            "TEXT_SECONDARY": DS.TEXT_SECONDARY,
            "TEXT_DISABLED": DS.TEXT_DISABLED,
            "TEXT_INVERSE": DS.TEXT_INVERSE,
            "ACCENT": DS.ACCENT,
            "ACCENT_HOVER": DS.ACCENT_HOVER,
            "ACCENT_PRESSED": DS.ACCENT_PRESSED,
            "ACCENT_SUBTLE": DS.ACCENT_SUBTLE,
            "ACCENT_GLOW": DS.ACCENT_GLOW,
            "SUCCESS": DS.SUCCESS,
            "SUCCESS_SUBTLE": DS.SUCCESS_SUBTLE,
            "WARNING": DS.WARNING,
            "WARNING_SUBTLE": DS.WARNING_SUBTLE,
            "DANGER": DS.DANGER,
            "DANGER_SUBTLE": DS.DANGER_SUBTLE,
            "INFO": DS.INFO,
            "GRID": DS.GRID,
            "GRID_MAJOR": DS.GRID_MAJOR,
            "CANVAS_BG": DS.CANVAS_BG,
            "CANVAS_AXIS": DS.CANVAS_AXIS,
            "PLOT_LINE_1": DS.PLOT_LINE_1,
            "PLOT_LINE_2": DS.PLOT_LINE_2,
            "PLOT_LINE_3": DS.PLOT_LINE_3,
            "PLOT_LINE_4": DS.PLOT_LINE_4,
        }

    @classmethod
    def get_color(cls, name: str, fallback: str = DS.TEXT) -> str:
        value = getattr(DS, name, None)
        if value is None:
            log.warning("ThemeManager.get_color: '%s' not found on DS.", name)
            return fallback
        return value

    @classmethod
    def get_stylesheet(cls) -> str:
        return DS.stylesheet()

    @classmethod
    def card_style(
        cls,
        bg: Optional[str] = None,
        border: Optional[str] = None,
        radius: Optional[int] = None,
    ) -> str:
        return DS.card_style(bg=bg, border=border, radius=radius)

    @classmethod
    def button_style(
        cls,
        accent: Optional[str] = None,
        variant: str = "default",
    ) -> str:
        return DS.button_style(accent=accent, variant=variant)

    @classmethod
    def input_style(cls) -> str:
        return DS.input_style()

    @classmethod
    def canvas_style(cls) -> str:
        return DS.canvas_style()

    @classmethod
    def slider_style(cls) -> str:
        return DS.slider_style()

    @classmethod
    def label_style(
        cls,
        size: Optional[int] = None,
        colour: Optional[str] = None,
        weight: Optional[int] = None,
        mono: bool = False,
    ) -> str:
        return DS.label_style(size=size, colour=colour, weight=weight, mono=mono)

    @classmethod
    def matplotlib_params(cls) -> Dict[str, object]:
        return {
            "figure.facecolor": DS.CANVAS_BG,
            "axes.facecolor": DS.CANVAS_BG,
            "axes.edgecolor": DS.CANVAS_AXIS,
            "axes.labelcolor": DS.TEXT_SECONDARY,
            "axes.titlecolor": DS.TEXT,
            "axes.grid": True,
            "grid.color": DS.GRID,
            "grid.linewidth": 0.5,
            "xtick.color": DS.TEXT_SECONDARY,
            "ytick.color": DS.TEXT_SECONDARY,
            "text.color": DS.TEXT,
            "font.family": "Arial",
            "lines.color": DS.PLOT_LINE_1,
            "patch.facecolor": DS.ACCENT,
            "figure.edgecolor": DS.BORDER,
            "savefig.facecolor": DS.CANVAS_BG,
            "legend.facecolor": DS.SURFACE,
            "legend.edgecolor": DS.BORDER,
            "legend.labelcolor": DS.TEXT,
        }

    @classmethod
    def plot_colour(cls, index: int) -> str:
        return DS.plot_colour(index)

    @classmethod
    def add_observer(cls, callback: ThemeObserver) -> None:
        if callback not in cls._observers:
            cls._observers.append(callback)
            log.debug("Theme observer registered (%s).", _cb_name(callback))

    @classmethod
    def remove_observer(cls, callback: ThemeObserver) -> None:
        try:
            cls._observers.remove(callback)
            log.debug("Theme observer removed (%s).", _cb_name(callback))
        except ValueError:
            pass

    @classmethod
    def clear_observers(cls) -> None:
        cls._observers.clear()

    @classmethod
    def observer_count(cls) -> int:
        return len(cls._observers)

    @classmethod
    def bind_application(cls, app) -> None:
        cls._app_ref = app
        log.debug("ThemeManager bound to QApplication.")

    @classmethod
    def _apply(cls) -> None:
        if cls._app_ref is not None:
            cls._app_ref.setStyleSheet(DS.stylesheet())

    @classmethod
    def _notify(cls, mode: str) -> None:
        dead: List[ThemeObserver] = []
        for callback in list(cls._observers):
            try:
                callback(mode)
            except Exception as exc:  # noqa: BLE001 - observer isolation
                log.error(
                    "Theme observer %s raised %s; removing it.",
                    _cb_name(callback),
                    exc,
                )
                dead.append(callback)
        for callback in dead:
            cls.remove_observer(callback)


def _build_theme_dict() -> Dict[str, str]:
    """Return a lightweight colour dictionary derived from the current DS."""
    return {
        "bg": getattr(DS, "BG_BASE", DS.BG_BASE),
        "card": getattr(DS, "BG_SURFACE", DS.BG_SURFACE),
        "border": getattr(DS, "BORDER", DS.BORDER),
        "text": getattr(DS, "TEXT_PRIMARY", DS.TEXT_PRIMARY),
        "accent": getattr(DS, "ACCENT", DS.ACCENT),
        "panel": getattr(DS, "SURFACE", DS.SURFACE),
    }


theme: Dict[str, str] = _build_theme_dict()


def _refresh_theme_cache() -> None:
    global theme
    theme = _build_theme_dict()


_refresh_theme_cache()


def _cb_name(callback: ThemeObserver) -> str:
    """Return a human-readable name for a callable."""
    try:
        return f"{callback.__self__.__class__.__name__}.{callback.__name__}"
    except AttributeError:
        return getattr(callback, "__name__", repr(callback))

