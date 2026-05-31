"""
ui/pages/search.py
===================
Full-text search across all registered simulation.
"""



from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
)

from core.simulation_registry import SimulationRegistry
from ui.pages.base import BasePage
from core.design_system import DS
from ui.widgets import SeparatorLine, SimulationListItem


class SearchPage(BasePage):
    """Full-text search across all registered simulation."""

    def __init__(self, registry: SimulationRegistry, parent=None) -> None:
        super().__init__(registry, parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(DS.GAP_LG * 2, DS.GAP_LG,
                                DS.GAP_LG * 2, DS.GAP_LG * 2)
        root.setSpacing(DS.GAP)

        title = QLabel("Search simulation")
        title.setObjectName("sectionTitle")
        root.addWidget(title)

        search_row = QHBoxLayout()
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Search by name, domain, tag…")
        self._search_input.setFixedHeight(42)
        self._search_input.textChanged.connect(self._on_query_changed)

        self._result_count = QLabel("Type to search")
        self._result_count.setStyleSheet(
            f"color: {DS.TEXT_SECONDARY}; background: transparent;"
        )

        search_row.addWidget(self._search_input, stretch=1)
        search_row.addWidget(self._result_count)

        root.addLayout(search_row)
        root.addWidget(SeparatorLine())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._results_container = QFrame()
        self._results_container.setStyleSheet("background: transparent;")
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setContentsMargins(0, 0, 0, 0)
        self._results_layout.setSpacing(DS.GAP)
        self._results_layout.addStretch()

        scroll.setWidget(self._results_container)
        root.addWidget(scroll, stretch=1)

    def refresh(self) -> None:
        self._on_query_changed(self._search_input.text())

    def focus_search(self) -> None:
        self._search_input.setFocus()

    def _on_query_changed(self, text: str) -> None:
        results = self._registry.search(text)

        while self._results_layout.count() > 1:
            item = self._results_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

        self._result_count.setText(
            f"{len(results)} result{'s' if len(results) != 1 else ''}"
        )

        for meta in results:
            row_widget = SimulationListItem(meta)
            row_widget.open_requested.connect(
                lambda sim_id: self.navigate_to.emit("simulation", sim_id)
            )
            self._results_layout.insertWidget(
                self._results_layout.count() - 1, row_widget
            )
