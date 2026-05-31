"""Chemistry element page with Overview, Properties, and Simulation tabs."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QLabel,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from modules.chemistry.atomic_structure_widget import AtomicStructureSimulationWidget
from modules.chemistry.navigation_state import ElementPageState
from modules.chemistry.periodic_table_service import ChemistryPeriodicTableService
from ui.pages.base import BasePage


class ElementPage(BasePage):
    """Element details shell used by the periodic table workflow."""

    def __init__(self, registry, chemistry_service: ChemistryPeriodicTableService, parent=None) -> None:
        super().__init__(registry, parent)
        self._service = chemistry_service
        self._state: ElementPageState | None = None
        self._current_element: dict[str, Any] | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(DS.GAP_LG, DS.GAP_LG, DS.GAP_LG, DS.GAP_LG)
        root.setSpacing(DS.GAP)

        self._title = QLabel("Element")
        self._title.setStyleSheet(DS.label_style(size=20, colour=DS.ACCENT, weight=700))
        root.addWidget(self._title)

        self._subtitle = QLabel("")
        self._subtitle.setStyleSheet(DS.label_style(size=13, colour=DS.TEXT_SECONDARY))
        root.addWidget(self._subtitle)

        self._tabs = QTabWidget()
        root.addWidget(self._tabs, stretch=1)

        self._overview_label = QLabel("No element loaded")
        self._overview_label.setWordWrap(True)
        self._overview_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._overview_label.setStyleSheet(DS.label_style(size=13, colour=DS.TEXT_PRIMARY))
        overview_page = QWidget()
        overview_layout = QVBoxLayout(overview_page)
        overview_layout.setContentsMargins(18, 18, 18, 18)
        overview_layout.addWidget(self._overview_label)
        overview_layout.addStretch(1)

        self._properties_label = QLabel("No element loaded")
        self._properties_label.setWordWrap(True)
        self._properties_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._properties_label.setStyleSheet(DS.label_style(size=13, colour=DS.TEXT_PRIMARY))
        properties_page = QWidget()
        properties_layout = QVBoxLayout(properties_page)
        properties_layout.setContentsMargins(18, 18, 18, 18)
        properties_layout.addWidget(self._properties_label)
        properties_layout.addStretch(1)

        self._simulation = AtomicStructureSimulationWidget(self._service)
        self._simulation.element_changed.connect(self._on_simulation_element_changed)
        self._simulation.back_to_dashboard_requested.connect(lambda: self.navigate_to.emit("__back__", None))

        self._tabs.addTab(overview_page, "Overview")
        self._tabs.addTab(properties_page, "Properties")
        self._tabs.addTab(self._simulation, "Simulation")

    def load_state(self, state: ElementPageState) -> None:
        self._state = state
        self._simulation.set_dashboard_state(state.dashboard_state)
        self._set_active_tab(state.active_tab)
        self._simulation.load_element(state.element_identifier)
        try:
            element = self._service.repo.load_element(state.element_identifier)
        except Exception:
            return
        self._apply_element(element)

    def refresh(self) -> None:
        super().refresh()
        if self._state is not None:
            self._set_active_tab(self._state.active_tab)

    def shutdown(self) -> None:
        self._simulation.shutdown()

    def _set_active_tab(self, tab_name: str) -> None:
        mapping = {"overview": 0, "properties": 1, "simulation": 2}
        self._tabs.setCurrentIndex(mapping.get(tab_name, 2))

    def _on_simulation_element_changed(self, element: object) -> None:
        if isinstance(element, dict):
            self._apply_element(element)
            if self._state is not None:
                self._state.element_identifier = str(element.get("symbol", self._state.element_identifier))

    def _apply_element(self, element: dict[str, Any]) -> None:
        self._current_element = dict(element)
        self._title.setText(f"{element.get('name', 'Element')} ({element.get('symbol', '')})")
        self._subtitle.setText(
            f"Atomic Number {element.get('atomic_number', '')}  |  {element.get('category', '')}  |  {element.get('state', '')}"
        )
        self._overview_label.setText(
            "\n".join(
                [
                    f"Name: {element.get('name', '')}",
                    f"Symbol: {element.get('symbol', '')}",
                    f"Atomic Number: {element.get('atomic_number', '')}",
                    f"Atomic Mass: {element.get('atomic_mass', '')}",
                    f"Category: {element.get('category', '')}",
                    f"State: {element.get('state', '')}",
                    f"Electron Configuration: {element.get('electron_configuration', '')}",
                ]
            )
        )
        shells = element.get("shells", [])
        shell_text = ", ".join(str(value) for value in shells) if isinstance(shells, list) else str(shells)
        self._properties_label.setText(
            "\n".join(
                [
                    f"Protons: {element.get('protons', '')}",
                    f"Neutrons: {element.get('neutrons', '')}",
                    f"Electrons: {element.get('electrons', '')}",
                    f"Shell Distribution: {shell_text}",
                    f"Period: {element.get('period', '')}",
                    f"Group: {element.get('group', '')}",
                    f"Series: {element.get('series', '')}",
                ]
            )
        )
