"""Chemistry Dashboard 1: top-level responsive domain navigation."""

from __future__ import annotations

import logging
import time

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QMessageBox,
    QFrame,
    QScrollArea,
    QVBoxLayout,
)

from core.application_context import get_active_module
from core.design_system import DS
from core.simulation_registry import SimulationRegistry
from modules.chemistry.chemistry_navigation_service import ChemistryNavigationService
from modules.chemistry.navigation_state import DomainDashboardContext
from ui.chemistry_widgets import (
    ClearableSearchBar,
    EmptyStateWidget,
    LoadingStateWidget,
    ResponsiveTileGrid,
    StatusBanner,
    TaxonomyTileCard,
)
from ui.pages.base import BasePage
from ui.widgets import SeparatorLine


log = logging.getLogger("ChemistrY.home_dashboard")


class HomeDashboard(BasePage):
    """Landing page for the taxonomy-driven chemistry dashboard."""

    def __init__(
        self,
        registry: SimulationRegistry,
        chemistry_navigation: ChemistryNavigationService,
        parent=None,
    ) -> None:
        super().__init__(registry, parent)
        self._chemistry_navigation = chemistry_navigation
        self._first_paint_recorded = False
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content = QFrame()
        content.setStyleSheet("background: transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(32, 20, 32, 32)
        root.setSpacing(16)

        self._hero = self._label("Chemistry Dashboard", 28, DS.ACCENT, 700)
        self._subtitle = self._label("", 13, DS.TEXT_SECONDARY, 500)
        self._warning = StatusBanner()

        self._search = ClearableSearchBar("Search domains...")
        self._search.text_changed.connect(self._on_search_changed)
        self._search.move_requested.connect(lambda _key: self._grid.focus_first_visible())

        self._loading = LoadingStateWidget()
        self._loading.set_message("Loading chemistry domains...")
        self._empty = EmptyStateWidget()
        self._empty.configure(
            title="No domains found",
            description="Try a different search term or clear the filter to see all chemistry domains.",
            icon="[]",
            primary_label="Clear Search",
            secondary_label="Refresh",
            primary_callback=self._search.clear,
            secondary_callback=self.refresh,
        )
        self._empty.hide()

        self._grid = ResponsiveTileGrid()
        self._grid.set_breakpoints(((1400, 5), (1100, 4), (800, 3), (560, 2), (0, 1)))

        root.addWidget(self._hero)
        root.addWidget(self._subtitle)
        root.addWidget(self._warning)
        root.addWidget(SeparatorLine())
        root.addWidget(self._search)
        root.addWidget(self._loading)
        root.addWidget(self._empty)
        root.addWidget(self._grid)
        root.addStretch(1)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def refresh(self) -> None:
        module = get_active_module()
        self._hero.setText(module.hero_title or "Chemistry Dashboard")
        self._subtitle.setText(
            "Select a chemistry domain to open its core tools and subdomains."
        )
        self._warning.set_message(self._chemistry_navigation.warning_message())
        started_at = time.perf_counter()
        self._loading.clear_timeout()
        self._render_domains(started_at, self._search.text)

    def _render_domains(self, started_at: float, query: str) -> None:
        try:
            domains = self._chemistry_navigation.domains(query)
            cards: list[TaxonomyTileCard] = []
            for domain in domains:
                subtitle = (
                    f"{len(domain.domain_tools)} core tool{'s' if len(domain.domain_tools) != 1 else ''} "
                    f"| {len(domain.subdomains)} subdomain{'s' if len(domain.subdomains) != 1 else ''}"
                )
                card = TaxonomyTileCard(
                    domain.domain_id,
                    domain.domain_label,
                    subtitle=subtitle,
                    icon_path=domain.icon_path,
                    accent_color=domain.theme_tokens.accent_color,
                    hover_color=domain.theme_tokens.hover_color,
                    background_color=domain.theme_tokens.background_color,
                )
                card.clicked.connect(self._open_domain)
                cards.append(card)
            self._grid.set_items(cards)
            self._grid.show()
            self._empty.setVisible(not cards)
            self._loading.hide()

            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            self._chemistry_navigation.record_performance(
                "tile_render",
                elapsed_ms,
                extra={"scope": "domains", "result_count": len(cards)},
            )
            if not self._first_paint_recorded:
                self._first_paint_recorded = True
                self._chemistry_navigation.record_performance(
                    "dashboard_first_paint",
                    elapsed_ms,
                    extra={"page": "home"},
                )
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to render chemistry home dashboard.")
            self._show_error(
                "Chemistry dashboard unavailable",
                "The chemistry domains could not be loaded right now.",
            )
            self._chemistry_navigation.track_event(
                "dashboard_render_error",
                extra={"page": "home", "error": str(exc)},
            )

    def _on_search_changed(self, text: str) -> None:
        started_at = time.perf_counter()
        self._render_domains(started_at, text)
        duration_ms = (time.perf_counter() - started_at) * 1000.0
        self._chemistry_navigation.track_search(
            "domains",
            text,
            duration_ms,
            result_count=len(self._chemistry_navigation.domains(text)),
        )

    def _open_domain(self, domain_id: str) -> None:
        try:
            context = DomainDashboardContext(domain_id=domain_id)
            self._chemistry_navigation.persist_navigation(
                last_domain=domain_id,
                last_subdomain=None,
                last_content_section=None,
            )
            self._chemistry_navigation.track_event(
                "domain_selected",
                domain_id=domain_id,
            )
            self.navigate_to.emit("fields", context)
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to open chemistry domain '%s'.", domain_id)
            self._chemistry_navigation.track_event(
                "navigation_error",
                domain_id=domain_id,
                extra={"error": str(exc), "target": "fields"},
            )
            self._show_error(
                "Unable to open domain",
                "That chemistry domain could not be opened. Please try again.",
            )

    def _show_loading(self, message: str) -> None:
        self._loading.set_message(message)
        self._loading.clear_timeout()
        self._loading.show()
        self._grid.hide()
        self._empty.hide()
        QTimer.singleShot(3000, lambda: self._loading.show_timeout("Loading is taking longer than expected."))

    def _show_error(self, title: str, message: str) -> None:
        self._loading.hide()
        QMessageBox.warning(self, title, message)

    @staticmethod
    def _label(text: str, size: int, color: str, weight: int):
        from PyQt6.QtWidgets import QLabel

        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet(
            f"color: {color}; font-size: {size}px; font-weight: {weight}; background: transparent;"
        )
        return label
