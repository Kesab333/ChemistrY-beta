"""
ui/pages/recent.py
===================
Displays recently opened simulation, ordered by usage count.
"""



from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
)

from core.simulation_registry import SimulationRegistry
from ui.pages.base import BasePage
from core.design_system import DS
from ui.widgets import SeparatorLine, SimulationListItem


class RecentPage(BasePage):
    """Displays recently opened simulation, ordered by usage count."""

    def __init__(self, registry: SimulationRegistry, parent=None) -> None:
        super().__init__(registry, parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(DS.GAP_LG * 2, DS.GAP_LG,
                                DS.GAP_LG * 2, DS.GAP_LG * 2)
        root.setSpacing(DS.GAP)

        title = QLabel("Recently Opened")
        title.setObjectName("sectionTitle")
        root.addWidget(title)
        root.addWidget(SeparatorLine())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._list_container = QFrame()
        self._list_container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(DS.GAP)
        self._list_layout.addStretch()

        scroll.setWidget(self._list_container)

        self._empty_label = QLabel(
            "🕑  No simulation opened yet.\n"
            "Run a simulation — it will appear here."
        )
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet(
            f"color: {DS.TEXT_DISABLED}; font-size: 15px;"
        )
        self._empty_label.setWordWrap(True)

        root.addWidget(scroll, stretch=1)
        root.addWidget(self._empty_label)

    def refresh(self) -> None:
        recent = self._registry.recent()

        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

        if not recent:
            self._empty_label.show()
        else:
            self._empty_label.hide()
            for meta in recent:
                row_widget = SimulationListItem(meta)
                row_widget.open_requested.connect(
                    lambda sim_id: self.navigate_to.emit("simulation", sim_id)
                )
                self._list_layout.insertWidget(
                    self._list_layout.count() - 1, row_widget
                )
