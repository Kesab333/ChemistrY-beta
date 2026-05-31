"""
core/simulation_widget.py
=========================
Base class for all ChemistrY simulation widgets.

Provides automatic theme support through ThemeManager observer pattern.
All simulations should inherit from this class instead of QWidget directly.

Usage
-----
    from core.simulation_widget import SimulationWidget

    class MySimulation(SimulationWidget):
        def __init__(self):
            super().__init__()
            self.build_ui()

        def refresh_theme(self):
            # Optional: implement theme refresh logic
            self.canvas.setStyleSheet(f"background: {DS.CANVAS_BG};")
            self.graph.setBackground(DS.CANVAS_BG)
"""

from PyQt6.QtWidgets import QWidget
from core.theme_manager import ThemeManager


class SimulationWidget(QWidget):
    """
    Base class for all ChemistrY simulation widgets.

    Automatically registers with ThemeManager for theme change notifications.
    Subclasses should implement refresh_theme() to update their appearance
    when the theme changes.

    The observer is automatically managed - no need to manually add/remove
    observers in subclasses.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        ThemeManager.add_observer(self._theme_changed)

    def _theme_changed(self, mode: str) -> None:
        """
        Called automatically when theme changes.
        Subclasses should implement refresh_theme() to handle theme updates.
        """
        if hasattr(self, "refresh_theme"):
            self.refresh_theme()

    def closeEvent(self, event):
        """
        Clean up theme observer when widget is closed.
        """
        ThemeManager.remove_observer(self._theme_changed)
        super().closeEvent(event)
