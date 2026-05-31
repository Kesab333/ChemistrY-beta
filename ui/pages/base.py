"""
ui/pages/base.py
=================
Abstract base class for all workspace pages.
"""



from typing import Any, Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QWidget

from core.simulation_registry import SimulationRegistry


class BasePage(QWidget):
    """
    Abstract base for all workspace pages.

    Every page receives a reference to the shared registry so it can pull
    live data.  Sub-classes override ``refresh()`` to reload their content
    when shown.

    Signals
    -------
    navigate_to(page_name, context)
        Emitted when the page wants to navigate somewhere else.
        Handled by WorkspaceStack.
    """

    navigate_to = pyqtSignal(str, object)

    def __init__(
        self,
        registry: SimulationRegistry,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._registry = registry

    def refresh(self) -> None:
        """Called by WorkspaceStack each time this page is made visible."""
