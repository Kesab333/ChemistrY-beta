"""
ui/pages/simulation_view.py
============================
Host container for a running simulation widget.

When a simulation is launched the page:
  1. Increments the simulation's ``open_count`` in the registry.
  2. Calls the plugin's factory function to get a QWidget.
  3. Embeds the widget in a scroll-area so it can be any size.

If the plugin has no factory a polished "coming soon" panel is shown.
"""

import logging
import traceback
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.simulation_registry import SimulationMeta, SimulationRegistry
from core.theme_manager import ThemeManager
from ui.pages.base import BasePage
from core.design_system import DS
from ui.widgets import GlowButton

log = logging.getLogger("ChemistrY.sim_view")


class SimulationViewPage(BasePage):
    """Host container for a running simulation widget."""

    def __init__(self, registry: SimulationRegistry, parent=None) -> None:
        super().__init__(registry, parent)
        self._current_meta: Optional[SimulationMeta] = None
        self._sim_widget:   Optional[QWidget]         = None
        self._theme_observer: Optional[callable]      = None
        self._build_ui()
        
        # Register self for theme updates
        ThemeManager.add_observer(self._on_theme_changed)
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._cleanup_embedded_simulation)

    # â”€â”€ Construction â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _build_ui(self) -> None:
        self._root_layout = QVBoxLayout(self)
        self._root_layout.setContentsMargins(0, 0, 0, 0)
        self._root_layout.setSpacing(0)

        # Top bar
        self._top_bar = QFrame()
        self._top_bar.setFixedHeight(52)
        self._update_top_bar_style()  # Use method for dynamic styling

        bar_layout = QHBoxLayout(self._top_bar)
        bar_layout.setContentsMargins(DS.GAP_LG, 0, DS.GAP_LG, 0)
        bar_layout.setSpacing(DS.GAP)

        self._back_btn = GlowButton("â† Back")
        self._back_btn.clicked.connect(
            lambda: self.navigate_to.emit("__back__", None)
        )

        self._sim_title = QLabel("Simulation")
        self._update_title_style()  # Use method for dynamic styling

        self._domain_pill = QLabel()
        self._domain_pill.setObjectName("pill")

        self._fav_btn = QPushButton("â˜†  Favourite")
        self._update_fav_btn_style()  # Use method for dynamic styling
        self._fav_btn.clicked.connect(self._toggle_favorite)

        bar_layout.addWidget(self._back_btn)
        bar_layout.addWidget(self._sim_title)
        bar_layout.addWidget(self._domain_pill)
        bar_layout.addStretch()
        bar_layout.addWidget(self._fav_btn)

        self._root_layout.addWidget(self._top_bar)

        # Simulation area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._update_scroll_style()  # Use method for dynamic styling

        self._sim_host = QWidget()
        self._sim_host.setStyleSheet("background: transparent;")
        self._sim_host_layout = QVBoxLayout(self._sim_host)
        self._sim_host_layout.setContentsMargins(
            DS.GAP_LG, DS.GAP_LG, DS.GAP_LG, DS.GAP_LG
        )
        self._sim_host_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self._scroll.setWidget(self._sim_host)
        self._root_layout.addWidget(self._scroll, stretch=1)

    # â”€â”€ Theme Update Methods â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _on_theme_changed(self, mode: str) -> None:
        """Called when theme changes."""
        self.refresh()

    def _update_top_bar_style(self) -> None:
        """Update top bar styling based on current theme."""
        self._top_bar.setStyleSheet(
            f"background: {DS.BG_SURFACE};"
            f" border-bottom: 1px solid {DS.BORDER};"
        )

    def _update_title_style(self) -> None:
        """Update title styling based on current theme."""
        self._sim_title.setStyleSheet(
            f"color: {DS.TEXT_PRIMARY}; font-size: 16px; font-weight: 700;"
            " background: transparent;"
        )

    def _update_fav_btn_style(self) -> None:
        """Update favorite button styling based on current theme."""
        self._fav_btn.setStyleSheet(
            f"background: transparent; border: 1px solid {DS.BORDER};"
            f" border-radius: {DS.RADIUS}px; color: {DS.TEXT_SECONDARY};"
            " padding: 4px 14px; font-size: 12px;"
        )
        
    def _update_scroll_style(self) -> None:
        """Update scroll area styling based on current theme."""
        # Use CANVAS_BG instead of BG_PRIMARY (which doesn't exist)
        self._scroll.setStyleSheet(
            f"QScrollArea {{ background: {DS.CANVAS_BG}; border: none; }}"
        )

    def _update_domain_pill_style(self) -> None:
        """Update domain pill styling based on current theme and domain."""
        if self._current_meta:
            colour = DS.DOMAIN_COLOURS.get(self._current_meta.domain, DS.ACCENT)
            self._domain_pill.setStyleSheet(
                f"background: transparent; color: {colour};"
                f" border: 1px solid {colour}; border-radius: 10px;"
                " padding: 2px 10px; font-size: 11px; font-weight: 700;"
            )

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def load_simulation(self, sim_id: str) -> None:
        meta = self._registry.by_id(sim_id)
        if meta is None:
            log.error("Simulation '%s' not found in registry.", sim_id)
            return

        meta.open_count += 1
        self._current_meta = meta

        colour = DS.DOMAIN_COLOURS.get(meta.domain, DS.ACCENT)
        self._sim_title.setText(meta.title)
        self._update_title_style()  # Reapply style after text change
        
        self._domain_pill.setText(meta.domain)
        self._update_domain_pill_style()  # Use dynamic styling
        
        self._fav_btn.setText(
            "â˜…  Unfavourite" if meta.is_favorite else "â˜†  Favourite"
        )
        self._update_fav_btn_style()  # Reapply style after text change

        self._clear_sim_host()

        if meta.factory:
            try:
                self._sim_widget = meta.factory()
                self._sim_host_layout.addWidget(self._sim_widget)

                # Theme auto-refresh for simulation widget
                def _sim_theme_observer(mode: str) -> None:
                    try:
                        if self._sim_widget is None:
                            return
                        if hasattr(self._sim_widget, "refresh_theme"):
                            self._sim_widget.refresh_theme()
                        else:
                            self._sim_widget.update()
                    except RuntimeError as exc:
                        if "has been deleted" in str(exc):
                            self._sim_widget = None

                if self._theme_observer is not None:
                    ThemeManager.remove_observer(self._theme_observer)
                self._theme_observer = _sim_theme_observer
                ThemeManager.add_observer(self._theme_observer)

                # Initial refresh of simulation widget when loaded
                if self._sim_widget and hasattr(self._sim_widget, "refresh_theme"):
                    self._sim_widget.refresh_theme()

                log.info("Loaded simulation: %s", meta.title)
            except Exception:
                log.error(
                    "Factory for '%s' raised:\n%s",
                    meta.title, traceback.format_exc()
                )
                self._show_error_placeholder(meta)
        else:
            self._show_coming_soon_placeholder(meta)

    def refresh(self) -> None:
        """Refresh the page and apply current theme to all UI elements."""
        super().refresh()

        # Update container UI elements
        self._update_top_bar_style()
        self._update_title_style()
        self._update_fav_btn_style()
        self._update_scroll_style()
        
        if self._current_meta:
            self._update_domain_pill_style()

        # Update embedded simulation widget
        if self._sim_widget is None:
            return

        try:
            if hasattr(self._sim_widget, 'refresh_theme'):
                self._sim_widget.refresh_theme()
        except RuntimeError as e:
            if "has been deleted" in str(e):
                # Widget has been deleted, clear the reference
                self._sim_widget = None
            else:
                raise
        except Exception as e:
            # Some PyQt operations may raise when the underlying C++ object is invalid.
            if "wrapped C/C++ object of type QWidget has been deleted" in str(e):
                self._sim_widget = None
            else:
                raise

    # â”€â”€ Internal â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _clear_sim_host(self) -> None:
        self._cleanup_embedded_simulation()

    def _cleanup_embedded_simulation(self) -> None:
        if self._theme_observer is not None:
            ThemeManager.remove_observer(self._theme_observer)
            self._theme_observer = None

        while self._sim_host_layout.count():
            item = self._sim_host_layout.takeAt(0)
            if not item:
                continue
            widget = item.widget()
            if widget is None:
                continue
            try:
                if hasattr(widget, "shutdown"):
                    widget.shutdown()
            except RuntimeError:
                pass
            try:
                widget.close()
            except RuntimeError:
                pass
            widget.deleteLater()
        self._sim_widget = None

    def _show_coming_soon_placeholder(self, meta: SimulationMeta) -> None:
        colour = DS.DOMAIN_COLOURS.get(meta.domain, DS.ACCENT)
        placeholder = QFrame()
        placeholder.setStyleSheet(
            f"QFrame {{ background: {DS.BG_SURFACE}; border: 1px dashed {colour};"
            f" border-radius: {DS.RADIUS_LG}px; }}"
        )
        inner = QVBoxLayout(placeholder)
        inner.setContentsMargins(40, 40, 40, 40)
        inner.setSpacing(12)
        inner.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel("âš—ï¸")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(
            "font-size: 56px; background: transparent; border: none;"
        )

        title_lbl = QLabel(meta.title)
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setStyleSheet(
            f"color: {colour}; font-size: 22px; font-weight: 700;"
            " background: transparent; border: none;"
        )

        msg_lbl = QLabel(
            "This simulation has been registered but its interactive widget\n"
            "has not been installed yet.  Add the plugin module to the\n"
            "'simulation/' directory to enable it."
        )
        msg_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        msg_lbl.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; font-size: 14px;"
            " background: transparent; border: none;"
        )

        inner.addWidget(icon_lbl)
        inner.addWidget(title_lbl)
        inner.addWidget(msg_lbl)
        self._sim_host_layout.addWidget(placeholder)

    def _show_error_placeholder(self, meta: SimulationMeta) -> None:
        placeholder = QLabel(
            f"âš ï¸  Failed to load '{meta.title}'.\n"
            "Check the application log for details."
        )
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet(
            f"color: {DS.ROSE}; font-size: 15px; background: transparent;"
        )
        self._sim_host_layout.addWidget(placeholder)

    def _toggle_favorite(self) -> None:
        if self._current_meta is None:
            return
        self._current_meta.is_favorite = not self._current_meta.is_favorite
        self._fav_btn.setText(
            "â˜…  Unfavourite" if self._current_meta.is_favorite else "â˜†  Favourite"
        )
        self._update_fav_btn_style()  # Reapply style after text change

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._cleanup_embedded_simulation()
        ThemeManager.remove_observer(self._on_theme_changed)
        super().closeEvent(event)

