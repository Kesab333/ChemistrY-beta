"""Chemistry Dashboard 2: domain tools and subdomain navigation."""

from __future__ import annotations

import logging
import time

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QMessageBox,
    QFrame,
    QLabel,
    QScrollArea,
    QVBoxLayout,
)

from core.design_system import DS
from core.simulation_registry import SimulationRegistry
from modules.chemistry.chemistry_navigation_service import ChemistryNavigationService
from modules.chemistry.navigation_state import ContentHubContext, DomainDashboardContext
from ui.chemistry_widgets import (
    ClearableSearchBar,
    EmptyStateWidget,
    LoadingStateWidget,
    ResponsiveTileGrid,
    StatusBanner,
    TaxonomyTileCard,
)
from ui.pages.base import BasePage
from ui.widgets import GlowButton, SeparatorLine


log = logging.getLogger("ChemistrY.subdomain_dashboard")


class PhysicsFieldsDashboard(BasePage):
    """Responsive domain-level dashboard for chemistry subdomains."""

    def __init__(
        self,
        registry: SimulationRegistry,
        chemistry_navigation: ChemistryNavigationService,
        parent=None,
    ) -> None:
        super().__init__(registry, parent)
        self._chemistry_navigation = chemistry_navigation
        self._domain_id = ""
        self._first_paint_recorded = False
        self._build_ui()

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

        self._back = GlowButton("Back to Chemistry Dashboard")
        self._back.clicked.connect(lambda: self.navigate_to.emit("home", None))
        self._title = QLabel("Domain")
        self._title.setStyleSheet(DS.label_style(size=24, colour=DS.ACCENT, weight=700))
        self._subtitle = QLabel("")
        self._subtitle.setWordWrap(True)
        self._subtitle.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_SECONDARY))
        self._warning = StatusBanner()
        self._search = ClearableSearchBar("Search core tools and subdomains...")
        self._search.text_changed.connect(self._on_search_changed)
        self._search.move_requested.connect(self._focus_first_result)

        self._loading = LoadingStateWidget()
        self._loading.set_message("Loading domain details...")

        self._tools_header = QLabel("Core Tools")
        self._tools_header.setStyleSheet(DS.label_style(size=18, colour=DS.ACCENT, weight=700))
        self._tools_grid = ResponsiveTileGrid()
        self._tools_grid.set_breakpoints(((1400, 2), (900, 2), (560, 1), (0, 1)))

        self._subdomains_header = QLabel("Subdomains")
        self._subdomains_header.setStyleSheet(DS.label_style(size=18, colour=DS.ACCENT, weight=700))
        self._subdomains_grid = ResponsiveTileGrid()
        self._subdomains_grid.set_breakpoints(((1400, 4), (1100, 4), (800, 3), (560, 2), (0, 1)))

        self._empty = EmptyStateWidget()
        self._empty.configure(
            title="No matching results",
            description="No chemistry tools or subdomains matched the current search.",
            icon="[]",
            primary_label="Clear Search",
            secondary_label="Go Home",
            primary_callback=self._search.clear,
            secondary_callback=lambda: self.navigate_to.emit("home", None),
        )
        self._empty.hide()

        root.addWidget(self._back)
        root.addWidget(self._title)
        root.addWidget(self._subtitle)
        root.addWidget(self._warning)
        root.addWidget(SeparatorLine())
        root.addWidget(self._search)
        root.addWidget(self._loading)
        root.addWidget(self._tools_header)
        root.addWidget(self._tools_grid)
        root.addWidget(self._subdomains_header)
        root.addWidget(self._subdomains_grid)
        root.addWidget(self._empty)
        root.addStretch(1)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def load_domain(self, domain: DomainDashboardContext | str) -> None:
        self._domain_id = domain.domain_id if isinstance(domain, DomainDashboardContext) else str(domain)
        self.refresh()

    def load_grade(self, grade: str) -> None:
        self._domain_id = grade
        self.refresh()

    def refresh(self) -> None:
        domain = self._chemistry_navigation.get_domain(self._domain_id)
        if domain is None:
            self._show_error(
                "Chemistry domain unavailable",
                "The selected chemistry domain could not be found.",
            )
            return
        self._title.setText(domain.domain_label)
        self._title.setStyleSheet(
            DS.label_style(size=24, colour=domain.theme_tokens.accent_color, weight=700)
        )
        self._subtitle.setText(
            "Explore core tools first, then dive into specialized chemistry subdomains."
        )
        self._warning.set_message(self._chemistry_navigation.warning_message())
        started_at = time.perf_counter()
        self._loading.clear_timeout()
        self._render_domain(started_at, self._search.text)

    def _render_domain(self, started_at: float, query: str) -> None:
        domain = self._chemistry_navigation.get_domain(self._domain_id)
        if domain is None:
            return
        try:
            tools = self._chemistry_navigation.domain_tools(domain.domain_id, query)
            subdomains = self._chemistry_navigation.subdomains(domain.domain_id, query)

            tool_cards: list[TaxonomyTileCard] = []
            for tool in tools:
                card = TaxonomyTileCard(
                    tool.tool_id,
                    tool.label,
                    subtitle="Core tool",
                    icon_path=tool.icon_path,
                    accent_color=domain.theme_tokens.accent_color,
                    hover_color=domain.theme_tokens.hover_color,
                    background_color=domain.theme_tokens.background_color,
                    large=True,
                )
                card.clicked.connect(self._open_tool)
                tool_cards.append(card)

            subdomain_cards: list[TaxonomyTileCard] = []
            for subdomain in subdomains:
                card = TaxonomyTileCard(
                    subdomain.subdomain_id,
                    subdomain.label,
                    subtitle="Open content hub",
                    icon_path=subdomain.icon_path,
                    accent_color=domain.theme_tokens.accent_color,
                    hover_color=domain.theme_tokens.hover_color,
                    background_color=domain.theme_tokens.background_color,
                )
                card.clicked.connect(self._open_subdomain)
                subdomain_cards.append(card)

            self._tools_grid.set_items(tool_cards)
            self._subdomains_grid.set_items(subdomain_cards)
            self._tools_header.setVisible(bool(tool_cards))
            self._tools_grid.setVisible(bool(tool_cards))
            self._subdomains_header.setVisible(bool(subdomain_cards))
            self._subdomains_grid.setVisible(bool(subdomain_cards))
            self._empty.setVisible(not tool_cards and not subdomain_cards)
            self._loading.hide()

            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            self._chemistry_navigation.record_performance(
                "tile_render",
                elapsed_ms,
                domain_id=domain.domain_id,
                extra={"scope": "domain_dashboard", "tool_count": len(tool_cards), "subdomain_count": len(subdomain_cards)},
            )
            if not self._first_paint_recorded:
                self._first_paint_recorded = True
                self._chemistry_navigation.record_performance(
                    "dashboard_first_paint",
                    elapsed_ms,
                    domain_id=domain.domain_id,
                    extra={"page": "fields"},
                )
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to render chemistry domain '%s'.", domain.domain_id)
            self._chemistry_navigation.track_event(
                "dashboard_render_error",
                domain_id=domain.domain_id,
                extra={"page": "fields", "error": str(exc)},
            )
            self._show_error(
                "Unable to open domain",
                "The selected chemistry domain could not be rendered.",
            )

    def _on_search_changed(self, text: str) -> None:
        if not self._domain_id:
            return
        started_at = time.perf_counter()
        self._render_domain(started_at, text)
        duration_ms = (time.perf_counter() - started_at) * 1000.0
        domain = self._chemistry_navigation.get_domain(self._domain_id)
        if domain is None:
            return
        result_count = len(self._chemistry_navigation.domain_tools(domain.domain_id, text)) + len(
            self._chemistry_navigation.subdomains(domain.domain_id, text)
        )
        self._chemistry_navigation.track_search(
            "subdomains",
            text,
            duration_ms,
            domain_id=domain.domain_id,
            result_count=result_count,
        )

    def _focus_first_result(self, _key: int) -> None:
        if self._tools_grid.isVisible():
            self._tools_grid.focus_first_visible()
            return
        if self._subdomains_grid.isVisible():
            self._subdomains_grid.focus_first_visible()

    def _open_tool(self, tool_id: str) -> None:
        try:
            launch = self._chemistry_navigation.resolve_domain_tool_launch(self._domain_id, tool_id)
            if launch is None:
                raise RuntimeError(f"No launch target registered for tool '{tool_id}'.")
            self._chemistry_navigation.persist_navigation(
                last_domain=self._domain_id,
                last_subdomain=None,
                last_content_section=None,
            )
            self._chemistry_navigation.track_event(
                "domain_tool_selected",
                domain_id=self._domain_id,
                extra={"tool_id": tool_id},
            )
            self.navigate_to.emit(*launch)
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to open chemistry tool '%s'.", tool_id)
            self._chemistry_navigation.track_event(
                "navigation_error",
                domain_id=self._domain_id,
                extra={"error": str(exc), "tool_id": tool_id},
            )
            self._show_error(
                "Unable to open tool",
                "That chemistry tool could not be opened. Please try again.",
            )

    def _open_subdomain(self, subdomain_id: str) -> None:
        try:
            context = ContentHubContext(
                domain_id=self._domain_id,
                subdomain_id=subdomain_id,
                last_content_section="topics",
            )
            self._chemistry_navigation.persist_navigation(
                last_domain=self._domain_id,
                last_subdomain=subdomain_id,
                last_content_section="topics",
            )
            self._chemistry_navigation.track_event(
                "subdomain_selected",
                domain_id=self._domain_id,
                subdomain_id=subdomain_id,
            )
            self.navigate_to.emit("content_hub", context)
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to open chemistry subdomain '%s'.", subdomain_id)
            self._chemistry_navigation.track_event(
                "navigation_error",
                domain_id=self._domain_id,
                subdomain_id=subdomain_id,
                extra={"error": str(exc)},
            )
            self._show_error(
                "Unable to open subdomain",
                "That chemistry subdomain could not be opened. Please try again.",
            )

    def _show_loading(self, message: str) -> None:
        self._loading.set_message(message)
        self._loading.clear_timeout()
        self._loading.show()
        self._tools_header.hide()
        self._tools_grid.hide()
        self._subdomains_header.hide()
        self._subdomains_grid.hide()
        self._empty.hide()
        QTimer.singleShot(3000, lambda: self._loading.show_timeout("Loading is taking longer than expected."))

    def _show_error(self, title: str, message: str) -> None:
        self._loading.hide()
        QMessageBox.warning(self, title, message)
