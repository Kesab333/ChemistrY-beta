"""Chemistry content hub shown after a subdomain is selected."""

from __future__ import annotations

import logging
import time

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.design_system import DS
from core.simulation_registry import SimulationRegistry
from modules.chemistry.chemistry_content_registry import ChemistryContentEntry
from modules.chemistry.chemistry_navigation_service import ChemistryNavigationService
from modules.chemistry.navigation_state import ContentHubContext, DomainDashboardContext
from ui.chemistry_widgets import (
    ClearableSearchBar,
    EmptyStateWidget,
    LoadingStateWidget,
    StatusBanner,
)
from ui.pages.base import BasePage
from ui.widgets import SeparatorLine


log = logging.getLogger("ChemistrY.content_hub")


class ContentEntryCard(QFrame):
    """Compact content card with a launch button."""

    open_requested = pyqtSignal(object, str)

    def __init__(
        self,
        entry: ChemistryContentEntry,
        section_key: str,
        accent_color: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._entry = entry
        self._section_key = section_key
        self._build_ui(accent_color)

    @property
    def button(self) -> QPushButton:
        return self._open_button

    def _build_ui(self, accent_color: str) -> None:
        self.setStyleSheet(
            f"background: {DS.BG_SURFACE}; border: 1px solid {DS.BORDER}; border-radius: {DS.RADIUS_LARGE}px;"
        )
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        info = QVBoxLayout()
        title = QLabel(self._entry.title)
        title.setStyleSheet(DS.label_style(size=14, colour=DS.TEXT_PRIMARY, weight=700))
        description = QLabel(self._entry.description or "Registered chemistry content.")
        description.setWordWrap(True)
        description.setStyleSheet(DS.label_style(size=11, colour=DS.TEXT_SECONDARY))
        info.addWidget(title)
        info.addWidget(description)

        self._open_button = QPushButton("Open")
        self._open_button.setStyleSheet(DS.button_style(accent=accent_color))
        self._open_button.clicked.connect(
            lambda: self.open_requested.emit(self._entry, self._section_key)
        )

        root.addLayout(info, stretch=1)
        root.addWidget(self._open_button)


class ChemistryContentHubPage(BasePage):
    """Searchable content hub for topics, simulations, and future modules."""

    def __init__(
        self,
        registry: SimulationRegistry,
        chemistry_navigation: ChemistryNavigationService,
        parent=None,
    ) -> None:
        super().__init__(registry, parent)
        self._chemistry_navigation = chemistry_navigation
        self._context: ContentHubContext | None = None
        self._first_paint_recorded = False
        self._section_widgets: dict[str, QWidget] = {}
        self._focus_targets: list[QPushButton] = []
        self._build_ui()

    def _build_ui(self) -> None:
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._scroll = scroll

        content = QFrame()
        content.setStyleSheet("background: transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(32, 20, 32, 32)
        root.setSpacing(16)

        self._breadcrumb = QLabel("Chemistry")
        self._breadcrumb.setStyleSheet(DS.label_style(size=12, colour=DS.TEXT_SECONDARY, weight=600))
        self._title = QLabel("Content Hub")
        self._title.setStyleSheet(DS.label_style(size=24, colour=DS.ACCENT, weight=700))
        self._warning = StatusBanner()
        self._search = ClearableSearchBar("Search topics, simulations, experiments, visualizations, and datasets...")
        self._search.text_changed.connect(self._on_search_changed)
        self._search.move_requested.connect(self._focus_first_result)
        self._loading = LoadingStateWidget()
        self._loading.set_message("Loading chemistry content...")

        self._sections_host = QWidget()
        self._sections_layout = QVBoxLayout(self._sections_host)
        self._sections_layout.setContentsMargins(0, 0, 0, 0)
        self._sections_layout.setSpacing(18)
        self._sections_layout.addStretch(1)

        root.addWidget(self._breadcrumb)
        root.addWidget(self._title)
        root.addWidget(self._warning)
        root.addWidget(SeparatorLine())
        root.addWidget(self._search)
        root.addWidget(self._loading)
        root.addWidget(self._sections_host)
        root.addStretch(1)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def load_context(self, context: ContentHubContext) -> None:
        self._context = context
        self.refresh()

    def refresh(self) -> None:
        if self._context is None:
            return
        domain = self._chemistry_navigation.get_domain(self._context.domain_id)
        subdomain = self._chemistry_navigation.get_subdomain(
            self._context.domain_id,
            self._context.subdomain_id,
        )
        if domain is None or subdomain is None:
            self._show_error(
                "Content hub unavailable",
                "The selected chemistry content hub could not be found.",
            )
            return

        self._breadcrumb.setText(f"Chemistry > {domain.domain_label} > {subdomain.label}")
        self._title.setText(subdomain.label)
        self._title.setStyleSheet(
            DS.label_style(size=24, colour=domain.theme_tokens.accent_color, weight=700)
        )
        self._warning.set_message(self._chemistry_navigation.warning_message())
        started_at = time.perf_counter()
        self._loading.clear_timeout()
        self._render_content(started_at, self._search.text)

    def _render_content(self, started_at: float, query: str) -> None:
        if self._context is None:
            return
        domain = self._chemistry_navigation.get_domain(self._context.domain_id)
        if domain is None:
            return
        try:
            grouped = self._chemistry_navigation.get_content_sections(
                self._context.domain_id,
                self._context.subdomain_id,
                query,
            )
            self._clear_sections()
            self._focus_targets = []
            self._section_widgets = {}

            insert_at = 0
            for section_key in self._chemistry_navigation.section_order():
                section_widget = QWidget()
                section_layout = QVBoxLayout(section_widget)
                section_layout.setContentsMargins(0, 0, 0, 0)
                section_layout.setSpacing(10)

                header = QLabel(self._chemistry_navigation.section_label(section_key))
                header.setStyleSheet(
                    DS.label_style(size=17, colour=domain.theme_tokens.accent_color, weight=700)
                )
                section_layout.addWidget(header)

                entries = grouped.get(section_key, [])
                if entries:
                    for entry in entries:
                        card = ContentEntryCard(entry, section_key, domain.theme_tokens.accent_color)
                        card.open_requested.connect(self._open_content)
                        section_layout.addWidget(card)
                        self._focus_targets.append(card.button)
                else:
                    empty = EmptyStateWidget()
                    empty.configure(
                        title=f"No {section_key} available yet",
                        description="This section is ready for future chemistry content and plugin registrations.",
                        icon="[]",
                        primary_label="Clear Search",
                        secondary_label="Back to Domain",
                        primary_callback=self._search.clear,
                        secondary_callback=lambda: self.navigate_to.emit(
                            "fields",
                            DomainDashboardContext(domain_id=self._context.domain_id),
                        ),
                    )
                    section_layout.addWidget(empty)

                self._section_widgets[section_key] = section_widget
                self._sections_layout.insertWidget(insert_at, section_widget)
                insert_at += 1

            self._sections_host.show()
            self._loading.hide()

            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            result_count = sum(len(entries) for entries in grouped.values())
            self._chemistry_navigation.record_performance(
                "tile_render",
                elapsed_ms,
                domain_id=self._context.domain_id,
                subdomain_id=self._context.subdomain_id,
                extra={"scope": "content_hub", "result_count": result_count},
            )
            if not self._first_paint_recorded:
                self._first_paint_recorded = True
                self._chemistry_navigation.record_performance(
                    "dashboard_first_paint",
                    elapsed_ms,
                    domain_id=self._context.domain_id,
                    subdomain_id=self._context.subdomain_id,
                    extra={"page": "content_hub"},
                )

            section_widget = self._section_widgets.get(self._context.last_content_section)
            if section_widget is not None:
                QTimer.singleShot(0, lambda widget=section_widget: self._scroll.ensureWidgetVisible(widget, 0, 24))
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to render chemistry content hub.")
            self._chemistry_navigation.track_event(
                "dashboard_render_error",
                domain_id=self._context.domain_id,
                subdomain_id=self._context.subdomain_id,
                extra={"page": "content_hub", "error": str(exc)},
            )
            self._show_error(
                "Unable to load content hub",
                "The chemistry content hub could not be rendered right now.",
            )

    def _on_search_changed(self, text: str) -> None:
        if self._context is None:
            return
        started_at = time.perf_counter()
        self._render_content(started_at, text)
        duration_ms = (time.perf_counter() - started_at) * 1000.0
        result_count = sum(
            len(entries)
            for entries in self._chemistry_navigation.get_content_sections(
                self._context.domain_id,
                self._context.subdomain_id,
                text,
            ).values()
        )
        self._chemistry_navigation.track_search(
            "content_hub",
            text,
            duration_ms,
            domain_id=self._context.domain_id,
            subdomain_id=self._context.subdomain_id,
            result_count=result_count,
        )

    def _focus_first_result(self, _key: int) -> None:
        if self._focus_targets:
            self._focus_targets[0].setFocus()

    def _open_content(self, entry: ChemistryContentEntry, section_key: str) -> None:
        if self._context is None:
            return
        try:
            launch = self._chemistry_navigation.launch_content(entry)
            self._chemistry_navigation.persist_navigation(
                last_domain=self._context.domain_id,
                last_subdomain=self._context.subdomain_id,
                last_content_section=section_key,
            )
            user_action = "simulation_opened" if section_key == "simulations" else "content_opened"
            self._chemistry_navigation.track_event(
                user_action,
                domain_id=self._context.domain_id,
                subdomain_id=self._context.subdomain_id,
                extra={"content_id": entry.content_id, "content_type": section_key},
            )
            if launch is None:
                QMessageBox.information(
                    self,
                    "Content coming soon",
                    "This chemistry content has been registered but does not have a launch handler yet.",
                )
                return
            self.navigate_to.emit(*launch)
        except Exception as exc:  # noqa: BLE001
            log.exception("Failed to open chemistry content '%s'.", entry.content_id)
            self._chemistry_navigation.track_event(
                "navigation_error",
                domain_id=self._context.domain_id,
                subdomain_id=self._context.subdomain_id,
                extra={"error": str(exc), "content_id": entry.content_id},
            )
            self._show_error(
                "Unable to open content",
                "That chemistry content could not be opened. Please try again.",
            )

    def _clear_sections(self) -> None:
        while self._sections_layout.count() > 1:
            item = self._sections_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

    def _show_loading(self, message: str) -> None:
        self._loading.set_message(message)
        self._loading.clear_timeout()
        self._loading.show()
        self._sections_host.hide()
        QTimer.singleShot(3000, lambda: self._loading.show_timeout("Loading is taking longer than expected."))

    def _show_error(self, title: str, message: str) -> None:
        self._loading.hide()
        QMessageBox.warning(self, title, message)
        self._sections_host.show()
