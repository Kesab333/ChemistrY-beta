"""
ui/pages/favorites.py
======================
Displays simulation the user has starred as favourites.
"""



from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
)

from core.simulation_registry import SimulationRegistry
from ui.pages.base import BasePage
from core.design_system import DS
from ui.widgets import SeparatorLine, SimulationListItem


class FavoritesPage(BasePage):
    """Displays simulation the user has starred."""

    def __init__(self, registry: SimulationRegistry, parent=None) -> None:
        super().__init__(registry, parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(DS.GAP_LG * 2, DS.GAP_LG,
                                DS.GAP_LG * 2, DS.GAP_LG * 2)
        root.setSpacing(DS.GAP)

        hdr = QHBoxLayout()
        title = QLabel("Favourites")
        title.setObjectName("sectionTitle")
        self._count_pill = QLabel("0")
        self._count_pill.setObjectName("pill")
        self._count_pill.setStyleSheet(
            f"background: transparent; color: {DS.AMBER};"
            f" border: 1px solid {DS.AMBER}; border-radius: 10px;"
            " padding: 2px 10px; font-size: 11px; font-weight: 700;"
        )
        hdr.addWidget(title)
        hdr.addWidget(self._count_pill)
        hdr.addStretch()
        root.addLayout(hdr)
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
            "⭐  No favourites yet.\n"
            "Star a simulation to pin it here for quick access."
        )
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet(
            f"color: {DS.TEXT_DISABLED}; font-size: 15px;"
        )
        self._empty_label.setWordWrap(True)

        root.addWidget(scroll, stretch=1)
        root.addWidget(self._empty_label)

    def refresh(self) -> None:
        favs = self._registry.favorites()
        self._count_pill.setText(str(len(favs)))

        while self._list_layout.count() > 1:
            item = self._list_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

        if not favs:
            self._empty_label.show()
        else:
            self._empty_label.hide()
            for meta in favs:
                row_widget = SimulationListItem(meta)
                row_widget.open_requested.connect(
                    lambda sim_id: self.navigate_to.emit("simulation", sim_id)
                )
                self._list_layout.insertWidget(
                    self._list_layout.count() - 1, row_widget
                )
