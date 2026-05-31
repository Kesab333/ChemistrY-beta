"""
ui/workspace.py
================
WorkspaceStack â€” manages all top-level pages and navigation history.

Other components call ``navigate_to(page_name, context)`` to switch
pages.  Navigation events are recorded in a NavHistory so that
``go_back()`` can unwind them.

Emits:
  navigation_changed(page_name)   â€” so HeaderNavigation can update its tab
  history_changed(can_go_back)    â€” enables / disables the back button
"""



import logging
import time
from typing import Any, Dict

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QMessageBox

from core.application_context import get_active_module_id
from core.app_state import mandatory_update_message
from modules.chemistry.chemistry_navigation_service import ChemistryNavigationService
from modules.chemistry.navigation_state import (
    ContentHubContext,
    DomainDashboardContext,
    ElementPageState,
)
from modules.chemistry.periodic_table_service import (
    ChemistryPeriodicTableService,
    PeriodicTableSessionState,
)
from PyQt6.QtWidgets import QStackedWidget

from core.simulation_registry import ScopedSimulationRegistry, SimulationRegistry
from ui.navigation import NavState, NavigationHistory
from ui.pages import (
    BasePage,
    ChemistryContentHubPage,
    FavoritesPage,
    HomeDashboard,
    ElementPage,
    PhysicsFieldsDashboard,
    PeriodicTableDashboardPage,
    RecentPage,
    SearchPage,
    SettingsPage,
    SimulationViewPage,
)

log = logging.getLogger("ChemistrY.workspace")


class WorkspaceStack(QStackedWidget):
    """QStackedWidget that orchestrates all workspace pages."""

    navigation_changed = pyqtSignal(str)   # logical page name
    history_changed    = pyqtSignal(bool)  # True if back is possible
    theme_changed      = pyqtSignal(str)   # forwarded from SettingsPage
    logout_requested   = pyqtSignal()

    # â”€â”€ Logical page name constants â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    PAGE_HOME       = "home"
    PAGE_FIELDS     = "fields"
    PAGE_GRADE      = "grade"
    PAGE_SEARCH     = "search"
    PAGE_FAVORITES  = "favorites"
    PAGE_RECENT     = "recent"
    PAGE_PERIODIC   = "periodic_table"
    PAGE_ELEMENT    = "element"
    PAGE_SIMULATION = "simulation"
    PAGE_SETTINGS   = "settings"
    PAGE_CONTENT_HUB = "content_hub"

    def __init__(
        self,
        registry: SimulationRegistry | ScopedSimulationRegistry,
        chemistry_service: ChemistryPeriodicTableService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._registry = registry
        self._chemistry_service = chemistry_service
        self._chemistry_navigation = ChemistryNavigationService(self._registry)
        self._history  = NavigationHistory()
        self._build_pages()

    # â”€â”€ Construction â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def _build_pages(self) -> None:
        self._home      = HomeDashboard(self._registry, self._chemistry_navigation)
        self._fields    = PhysicsFieldsDashboard(self._registry, self._chemistry_navigation)
        self._search    = SearchPage(self._registry)
        self._favorites = FavoritesPage(self._registry)
        self._recent    = RecentPage(self._registry)
        self._periodic  = PeriodicTableDashboardPage(self._registry, self._chemistry_service)
        self._element   = ElementPage(self._registry, self._chemistry_service)
        self._sim_view  = SimulationViewPage(self._registry)
        self._settings  = SettingsPage(self._registry)
        self._content_hub = ChemistryContentHubPage(self._registry, self._chemistry_navigation)

        self._pages: Dict[str, BasePage] = {
            self.PAGE_HOME:       self._home,
            self.PAGE_FIELDS:     self._fields,
            self.PAGE_GRADE:      self._fields,  # Reuse fields page for grade view
            self.PAGE_SEARCH:     self._search,
            self.PAGE_FAVORITES:  self._favorites,
            self.PAGE_RECENT:     self._recent,
            self.PAGE_PERIODIC:   self._periodic,
            self.PAGE_ELEMENT:    self._element,
            self.PAGE_SIMULATION: self._sim_view,
            self.PAGE_SETTINGS:   self._settings,
            self.PAGE_CONTENT_HUB: self._content_hub,
        }

        for page in self._pages.values():
            self.addWidget(page)
            page.navigate_to.connect(self.navigate_to)

        # Forward theme changes from the settings page
        self._settings.theme_changed.connect(self.theme_changed.emit)
        self._settings.logout_requested.connect(self.logout_requested.emit)
        self._settings.update_status_changed.connect(self._on_update_status_changed)

        start_page, start_context = self._chemistry_navigation.restore_route()
        self.navigate_to(start_page, start_context)

    # â”€â”€ Public API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def navigate_to(self, page_name: str, context: Any) -> None:
        """Switch the visible page and push a history entry."""
        if page_name == "__back__":
            self.go_back()
            return
        started_at = time.perf_counter()

        current_state = self._history.current()
        if current_state is not None and current_state.page_label == self.PAGE_PERIODIC:
            current_state.context = self._periodic.current_session_state()

        if page_name == self.PAGE_SIMULATION:
            update_block_message = mandatory_update_message(get_active_module_id())
            if update_block_message:
                QMessageBox.warning(
                    self,
                    "Simulation Blocked",
                    update_block_message,
                )
                page_name = self.PAGE_SETTINGS
                context = None

        page = self._pages.get(page_name)
        if page is None:
            log.warning("Unknown page requested: '%s'", page_name)
            return

        skip_refresh = False

        # Context-specific pre-load
        if page_name == self.PAGE_FIELDS and isinstance(context, str):
            self._fields.load_domain(context)
            skip_refresh = True
        elif page_name == self.PAGE_FIELDS and isinstance(context, DomainDashboardContext):
            self._fields.load_domain(context)
            skip_refresh = True
        elif page_name == self.PAGE_GRADE and isinstance(context, str):
            self._fields.load_grade(context)
            skip_refresh = True
        elif page_name == self.PAGE_SIMULATION and isinstance(context, str):
            self._sim_view.load_simulation(context)
            self._track_simulation_open(context, current_state)
        elif page_name == self.PAGE_PERIODIC:
            self._periodic.restore_session_state(
                context if isinstance(context, PeriodicTableSessionState) else None
            )
        elif page_name == self.PAGE_CONTENT_HUB and isinstance(context, ContentHubContext):
            self._content_hub.load_context(context)
            skip_refresh = True
        elif page_name == self.PAGE_ELEMENT and isinstance(context, ElementPageState):
            self._element.load_state(context)
        elif page_name == self.PAGE_SEARCH:
            QTimer.singleShot(50, self._search.focus_search)

        if not skip_refresh:
            page.refresh()
        self.setCurrentWidget(page)

        idx = self.currentIndex()
        self._history.push(
            NavState(page_index=idx, page_label=page_name, context=context)
        )
        self.navigation_changed.emit(page_name)
        self.history_changed.emit(self._history.can_go_back())
        self._persist_navigation_state(page_name, context)
        self._chemistry_navigation.record_performance(
            "navigation_transition",
            (time.perf_counter() - started_at) * 1000.0,
            domain_id=self._context_domain_id(context),
            subdomain_id=self._context_subdomain_id(context),
            extra={"page_name": page_name},
        )

    def go_back(self) -> None:
        """Pop the history stack and restore the previous page."""
        started_at = time.perf_counter()
        prev = self._history.pop()
        if prev is None:
            return

        page = self._pages.get(prev.page_label)
        if page:
            skip_refresh = False
            if prev.page_label == self.PAGE_FIELDS and isinstance(
                prev.context, str
            ):
                self._fields.load_domain(prev.context)
                skip_refresh = True
            elif prev.page_label == self.PAGE_GRADE and isinstance(
                prev.context, str
            ):
                self._fields.load_grade(prev.context)
                skip_refresh = True
            elif prev.page_label == self.PAGE_CONTENT_HUB and isinstance(prev.context, ContentHubContext):
                self._content_hub.load_context(prev.context)
                skip_refresh = True
            elif prev.page_label == self.PAGE_PERIODIC:
                self._periodic.restore_session_state(
                    prev.context if isinstance(prev.context, PeriodicTableSessionState) else None
                )
            elif prev.page_label == self.PAGE_ELEMENT and isinstance(prev.context, ElementPageState):
                self._element.load_state(prev.context)
            if not skip_refresh:
                page.refresh()
            self.setCurrentWidget(page)
            self.navigation_changed.emit(prev.page_label)
            self._persist_navigation_state(prev.page_label, prev.context)
            self._chemistry_navigation.track_event(
                "back_navigation",
                domain_id=self._context_domain_id(prev.context),
                subdomain_id=self._context_subdomain_id(prev.context),
                extra={"page_name": prev.page_label},
            )
        self.history_changed.emit(self._history.can_go_back())
        self._chemistry_navigation.record_performance(
            "navigation_transition",
            (time.perf_counter() - started_at) * 1000.0,
            domain_id=self._context_domain_id(prev.context),
            subdomain_id=self._context_subdomain_id(prev.context),
            extra={"page_name": prev.page_label, "direction": "back"},
        )

    def set_module(self, module_id: str) -> None:
        """Switch the active module view and reset navigation to Home."""
        if hasattr(self._registry, "set_module"):
            self._registry.set_module(module_id)
        self._history.clear()
        self.navigate_to(self.PAGE_HOME, None)

    def refresh_current_page(self) -> None:
        """Refresh the current page after registry or theme changes."""
        current = self.currentWidget()
        if isinstance(current, BasePage):
            current.refresh()

    @property
    def can_go_back(self) -> bool:
        return self._history.can_go_back()

    def _on_update_status_changed(self) -> None:
        """Move the user away from a running simulation if an update became mandatory."""
        if mandatory_update_message(get_active_module_id()) and self.currentWidget() is self._sim_view:
            self.navigate_to(self.PAGE_SETTINGS, None)

    def shutdown(self) -> None:
        for page in (self._element, self._sim_view):
            if hasattr(page, "shutdown"):
                page.shutdown()

    def _persist_navigation_state(self, page_name: str, context: Any) -> None:
        if page_name == self.PAGE_HOME:
            self._chemistry_navigation.persist_navigation(
                last_domain=None,
                last_subdomain=None,
                last_content_section=None,
            )
        elif page_name == self.PAGE_FIELDS:
            domain_id = context.domain_id if isinstance(context, DomainDashboardContext) else context if isinstance(context, str) else None
            self._chemistry_navigation.persist_navigation(
                last_domain=domain_id,
                last_subdomain=None,
                last_content_section=None,
            )
        elif page_name == self.PAGE_CONTENT_HUB and isinstance(context, ContentHubContext):
            self._chemistry_navigation.persist_navigation(
                last_domain=context.domain_id,
                last_subdomain=context.subdomain_id,
                last_content_section=context.last_content_section,
            )

    def _track_simulation_open(self, sim_id: str, current_state: Any) -> None:
        simulation = self._registry.by_id(sim_id)
        domain_id = getattr(simulation, "domain_id", None) if simulation is not None else None
        subdomain_id = getattr(simulation, "subdomain_id", None) if simulation is not None else None
        if domain_id is None and isinstance(current_state, NavState):
            domain_id = self._context_domain_id(current_state.context)
            subdomain_id = self._context_subdomain_id(current_state.context)
        self._chemistry_navigation.track_event(
            "simulation_opened",
            domain_id=domain_id,
            subdomain_id=subdomain_id,
            extra={"simulation_id": sim_id},
        )

    @staticmethod
    def _context_domain_id(context: Any) -> str | None:
        if isinstance(context, DomainDashboardContext):
            return context.domain_id
        if isinstance(context, ContentHubContext):
            return context.domain_id
        return None

    @staticmethod
    def _context_subdomain_id(context: Any) -> str | None:
        if isinstance(context, ContentHubContext):
            return context.subdomain_id
        return None

