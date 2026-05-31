"""Typed navigation state for chemistry workspace pages."""

from __future__ import annotations

from dataclasses import dataclass, field

from modules.chemistry.periodic_table_service import PeriodicTableSessionState


@dataclass(slots=True, frozen=True)
class DomainDashboardContext:
    """Navigation context for the chemistry subdomain dashboard."""

    domain_id: str


@dataclass(slots=True, frozen=True)
class ContentHubContext:
    """Navigation context for the chemistry content hub."""

    domain_id: str
    subdomain_id: str
    last_content_section: str = "topics"


@dataclass(slots=True)
class ElementPageState:
    """Navigation context for the chemistry element page."""

    element_identifier: str
    active_tab: str = "simulation"
    dashboard_state: PeriodicTableSessionState = field(default_factory=PeriodicTableSessionState)
