"""
ui/main_window.py
==================
Root application window for the standalone desktop shell.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from PyQt6.QtCore import QEvent, QSize, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.application_context import get_active_module
from core.app_state import clear_auth_state
from core.auth_client import AuthClient
from core.design_system import DS
from modules.chemistry.periodic_table_service import ChemistryPeriodicTableService
from core.simulation_registry import SimulationRegistry
from simulation.loader import SimulationLoader
from ui.header import HeaderNavigation
from ui.pages import AboutPage, SplashPage
from ui.workspace import WorkspaceStack

log = logging.getLogger("ChemistrY.main_window")


class MainWindow(QMainWindow):
    """Root application window for ChemistrY Simulation Software."""

    first_paint_completed = pyqtSignal(float)
    visibility_changed = pyqtSignal(bool)

    PHASE_SPLASH = 0
    PHASE_ABOUT = 1
    PHASE_APP = 2

    def __init__(self) -> None:
        super().__init__()
        self._first_paint_started_at = time.perf_counter()
        self._first_paint_reported = False
        self._first_paint_deadline_timer = QTimer(self)
        self._first_paint_deadline_timer.setSingleShot(True)
        self._first_paint_deadline_timer.setInterval(500)
        self._first_paint_deadline_timer.timeout.connect(self._on_first_paint_deadline)
        self._registry = SimulationRegistry()
        self._scoped_registry = self._registry.scoped(get_active_module().id)
        self._chemistry_service = ChemistryPeriodicTableService(self)
        self._loader = SimulationLoader(
            registry=self._registry,
            plugin_root=Path(__file__).parent.parent / "simulation",
        )
        self._plugins_discovered = False
        self._build_window()
        self._build_central()
        self._wire_signals()
        log.info("MainWindow initialised - starting on SplashPage.")
        self.begin_first_paint_tracking()

    def _build_window(self) -> None:
        self.setWindowTitle(get_active_module().display_name)
        self.setMinimumSize(QSize(1024, 680))
        self.resize(QSize(1400, 860))

        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def _build_central(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._outer_stack = QStackedWidget()

        self._splash_page = SplashPage()
        self._outer_stack.addWidget(self._splash_page)

        self._about_page = AboutPage()
        self._outer_stack.addWidget(self._about_page)

        self._app_shell = QWidget()
        shell_layout = QVBoxLayout(self._app_shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        self._header = HeaderNavigation()
        self._workspace = WorkspaceStack(self._scoped_registry, self._chemistry_service)

        shell_layout.addWidget(self._header)
        shell_layout.addWidget(self._workspace, stretch=1)

        self._outer_stack.addWidget(self._app_shell)
        self._outer_stack.setCurrentIndex(self.PHASE_SPLASH)

        root.addWidget(self._outer_stack)

    def _wire_signals(self) -> None:
        self._splash_page.enter_requested.connect(self._go_to_about)
        self._about_page.continue_requested.connect(self._go_to_app)

        self._header.navigate_requested.connect(self._workspace.navigate_to)
        self._header.back_requested.connect(self._workspace.go_back)

        self._workspace.navigation_changed.connect(self._header.on_navigation_changed)
        self._workspace.history_changed.connect(self._header.on_history_changed)
        self._workspace.theme_changed.connect(self._apply_theme)
        self._workspace.logout_requested.connect(self._logout)
        self.first_paint_completed.connect(self._schedule_deferred_startup)

    def _go_to_about(self) -> None:
        log.debug("Navigating: Splash -> About")
        self._outer_stack.setCurrentIndex(self.PHASE_ABOUT)

    def _go_to_app(self) -> None:
        log.debug("Navigating: About -> Workspace")
        self._outer_stack.setCurrentIndex(self.PHASE_APP)
        if not self._plugins_discovered:
            QTimer.singleShot(120, self.start_plugin_discovery)

    def _apply_theme(self, mode: str) -> None:
        log.debug("Applying theme: %s", mode)
        app = QApplication.instance()
        if app:
            palette = QPalette()
            palette.setColor(QPalette.ColorRole.Window, QColor(DS.BG_BASE))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(DS.TEXT_PRIMARY))
            palette.setColor(QPalette.ColorRole.Base, QColor(DS.BG_SURFACE))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor(DS.BG_ELEVATED))
            palette.setColor(QPalette.ColorRole.Text, QColor(DS.TEXT_PRIMARY))
            palette.setColor(QPalette.ColorRole.Button, QColor(DS.BG_ELEVATED))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor(DS.TEXT_PRIMARY))
            palette.setColor(QPalette.ColorRole.Highlight, QColor(DS.ACCENT_DIM))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor(DS.ACCENT))
            app.setPalette(palette)
            app.setStyleSheet(DS.stylesheet())

        self._header.refresh_style()
        self._workspace.refresh_current_page()
        self._app_shell.update()
        self._workspace.update()

    def start_plugin_discovery(self) -> None:
        if self._plugins_discovered:
            return
        count = self._loader.discover()
        self._plugins_discovered = True
        log.info("Plugin discovery complete - %d simulation(s) available.", count)
        self._workspace.refresh_current_page()

    @property
    def registry(self) -> SimulationRegistry:
        return self._registry

    def _logout(self) -> None:
        """Clear the local session and close the application."""
        active_module = get_active_module()
        AuthClient().clear_token()
        clear_auth_state(module_id=active_module.id)
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def begin_first_paint_tracking(self, started_at: float | None = None) -> None:
        """Reset first-paint tracking for startup diagnostics."""
        self._first_paint_started_at = started_at if started_at is not None else time.perf_counter()
        self._first_paint_reported = False
        self._first_paint_deadline_timer.start()

    def is_operationally_visible(self) -> bool:
        """Return whether the main window is visible enough for background retries."""
        return self.isVisible() and not self.isMinimized()

    def _emit_visibility(self) -> None:
        self.visibility_changed.emit(self.is_operationally_visible())

    def _on_first_paint_deadline(self) -> None:
        if self._first_paint_reported:
            return
        elapsed_ms = (time.perf_counter() - self._first_paint_started_at) * 1000.0
        log.warning("First paint deadline missed (%.1f ms).", elapsed_ms)

    def _schedule_deferred_startup(self, _elapsed_ms: float) -> None:
        QTimer.singleShot(0, self._chemistry_service.start_deferred_startup)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        if self._first_paint_reported or not self.isVisible():
            return
        self._first_paint_reported = True
        self._first_paint_deadline_timer.stop()
        elapsed_ms = (time.perf_counter() - self._first_paint_started_at) * 1000.0
        log.info("First paint completed in %.1f ms.", elapsed_ms)
        self.first_paint_completed.emit(elapsed_ms)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._emit_visibility()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        super().hideEvent(event)
        self._emit_visibility()

    def changeEvent(self, event) -> None:  # type: ignore[override]
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._emit_visibility()

    def shutdown(self) -> None:
        self._workspace.shutdown()
        self._chemistry_service.shutdown()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self.shutdown()
        super().closeEvent(event)
