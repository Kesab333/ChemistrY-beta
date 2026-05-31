"""Chemistry taxonomy, persistence, telemetry, and content integration service."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from core.app_state import load_app_state, save_app_state
from core.app_storage import get_app_storage_file
from core.runtime_paths import resource_path
from modules.app_registry import DEFAULT_MODULE_ID
from modules.chemistry.chemistry_content_registry import (
    ChemistryContentEntry,
    get_chemistry_content_registry,
)
from modules.chemistry.chemistry_taxonomy import (
    ChemistryTaxonomy,
    DomainDefinition,
    DomainToolDefinition,
    SubdomainDefinition,
    TaxonomyValidationError,
    build_taxonomy,
    empty_taxonomy,
    load_authoritative_taxonomy_payload,
)
from modules.chemistry.chemistry_taxonomy_migrations import migrate_taxonomy_payload
from modules.chemistry.navigation_state import ContentHubContext, DomainDashboardContext


log = logging.getLogger("ChemistrY.chemistry.navigation")

CHEMISTRY_NAVIGATION_SETTINGS_KEY = "chemistry_navigation"
LAST_KNOWN_GOOD_TAXONOMY_FILE = get_app_storage_file("chemistry_taxonomy_cache.json")
CHEMISTRY_TELEMETRY_FILE = get_app_storage_file("chemistry_telemetry.jsonl")

PERFORMANCE_TARGETS_MS = {
    "dashboard_first_paint": 1000.0,
    "tile_render": 200.0,
    "search_response": 100.0,
    "navigation_transition": 150.0,
}

SECTION_TITLES = {
    "topics": "Topics",
    "simulations": "Simulations",
    "experiments": "Experiments",
    "visualizations": "Visualizations",
    "datasets": "Datasets",
}
SECTION_ORDER = tuple(SECTION_TITLES)


@dataclass(slots=True, frozen=True)
class ChemistryStartupIssue:
    """Recoverable problem reported while bootstrapping chemistry navigation."""

    message: str
    severity: str = "warning"


LaunchResolver = Callable[[], tuple[str, object | None]]


def _open_periodic_table() -> tuple[str, object | None]:
    return "periodic_table", None


LAUNCH_HANDLER_REGISTRY: dict[str, LaunchResolver] = {
    "open_periodic_table": _open_periodic_table,
}


class ChemistryNavigationService:
    """Shared chemistry navigation state and integration surface."""

    def __init__(self, registry: Any) -> None:
        self._registry = registry
        self._content_registry = get_chemistry_content_registry()
        self._taxonomy = empty_taxonomy()
        self._startup_issues: list[ChemistryStartupIssue] = []
        self._degraded = False
        self._load_taxonomy()
        self._validate_saved_navigation()

    @property
    def taxonomy(self) -> ChemistryTaxonomy:
        return self._taxonomy

    @property
    def startup_issues(self) -> tuple[ChemistryStartupIssue, ...]:
        return tuple(self._startup_issues)

    @property
    def degraded(self) -> bool:
        return self._degraded

    def warning_message(self) -> str | None:
        if not self._startup_issues:
            return None
        return "\n".join(issue.message for issue in self._startup_issues)

    def domains(self, query: str = "") -> tuple[DomainDefinition, ...]:
        query_text = query.strip().lower()
        matches = [
            domain
            for domain in self._taxonomy.domains
            if self._is_enabled(domain.feature_flags)
            and (
                not query_text
                or query_text in domain.domain_label.lower()
                or query_text in domain.domain_id.lower()
            )
        ]
        return tuple(sorted(matches, key=lambda item: item.ordering_index))

    def get_domain(self, domain_id: str) -> DomainDefinition | None:
        return self._taxonomy.get_domain(domain_id)

    def domain_tools(self, domain_id: str, query: str = "") -> tuple[DomainToolDefinition, ...]:
        domain = self.get_domain(domain_id)
        if domain is None:
            return ()
        query_text = query.strip().lower()
        matches = [
            tool
            for tool in domain.domain_tools
            if self._is_enabled(tool.feature_flags)
            and (
                not query_text
                or query_text in tool.label.lower()
                or query_text in tool.tool_id.lower()
            )
        ]
        return tuple(sorted(matches, key=lambda item: item.ordering_index))

    def subdomains(self, domain_id: str, query: str = "") -> tuple[SubdomainDefinition, ...]:
        domain = self.get_domain(domain_id)
        if domain is None:
            return ()
        query_text = query.strip().lower()
        matches = [
            subdomain
            for subdomain in domain.subdomains
            if self._is_enabled(subdomain.feature_flags)
            and (
                not query_text
                or query_text in subdomain.label.lower()
                or query_text in subdomain.subdomain_id.lower()
            )
        ]
        return tuple(sorted(matches, key=lambda item: item.ordering_index))

    def get_subdomain(self, domain_id: str, subdomain_id: str) -> SubdomainDefinition | None:
        return self._taxonomy.get_subdomain(domain_id, subdomain_id)

    def resolve_domain_tool_launch(
        self,
        domain_id: str,
        tool_id: str,
    ) -> tuple[str, object | None] | None:
        domain = self.get_domain(domain_id)
        if domain is None:
            return None
        for tool in domain.domain_tools:
            if tool.tool_id == tool_id and self._is_enabled(tool.feature_flags):
                resolver = LAUNCH_HANDLER_REGISTRY.get(tool.launch_handler)
                if resolver is not None:
                    return resolver()
        return None

    def section_label(self, section_key: str) -> str:
        return SECTION_TITLES.get(section_key, section_key.replace("_", " ").title())

    def section_order(self) -> tuple[str, ...]:
        return SECTION_ORDER

    def get_content_sections(
        self,
        domain_id: str,
        subdomain_id: str,
        query: str = "",
    ) -> dict[str, list[ChemistryContentEntry]]:
        query_text = query.strip().lower()
        grouped: dict[str, list[ChemistryContentEntry]] = {key: [] for key in SECTION_ORDER}

        for entry in self._content_registry.by_subdomain(domain_id, subdomain_id):
            if query_text and not self._content_matches(entry, query_text):
                continue
            grouped[entry.content_type].append(entry)

        for meta in self._registry.all():
            if getattr(meta, "domain_id", None) != domain_id or getattr(meta, "subdomain_id", None) != subdomain_id:
                continue
            adapted = ChemistryContentEntry(
                content_id=f"simulation::{meta.id}",
                title=meta.title,
                domain_id=domain_id,
                subdomain_id=subdomain_id,
                content_type="simulations",
                launch_handler=lambda sim_id=meta.id: ("simulation", sim_id),
                description=meta.description,
                tags=tuple(meta.tags),
            )
            if query_text and not self._content_matches(adapted, query_text):
                continue
            grouped["simulations"].append(adapted)

        for section_key in grouped:
            grouped[section_key] = sorted(grouped[section_key], key=lambda item: item.title.lower())
        return grouped

    def launch_content(self, entry: ChemistryContentEntry) -> tuple[str, object | None] | None:
        if entry.launch_handler is None:
            return None
        return entry.launch_handler()

    def restore_route(self) -> tuple[str, object | None]:
        navigation = self._navigation_settings()
        domain_id = navigation.get("last_domain")
        subdomain_id = navigation.get("last_subdomain")
        section = navigation.get("last_content_section") or "topics"

        if not isinstance(domain_id, str) or self.get_domain(domain_id) is None:
            return "home", None
        if isinstance(subdomain_id, str) and self.get_subdomain(domain_id, subdomain_id):
            if section not in SECTION_ORDER:
                return "home", None
            return "content_hub", ContentHubContext(
                domain_id=domain_id,
                subdomain_id=subdomain_id,
                last_content_section=section,
            )
        return "fields", DomainDashboardContext(domain_id=domain_id)

    def persist_navigation(
        self,
        *,
        last_domain: str | None = None,
        last_subdomain: str | None = None,
        last_content_section: str | None = None,
    ) -> None:
        state = load_app_state()
        settings = state.settings.setdefault(DEFAULT_MODULE_ID, {})
        settings[CHEMISTRY_NAVIGATION_SETTINGS_KEY] = {
            "last_domain": last_domain,
            "last_subdomain": last_subdomain,
            "last_content_section": last_content_section,
        }
        save_app_state(state)

    def track_event(
        self,
        user_action: str,
        *,
        domain_id: str | None = None,
        subdomain_id: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "domain_id": domain_id,
            "subdomain_id": subdomain_id,
            "user_action": user_action,
        }
        if extra:
            payload.update(extra)
        try:
            CHEMISTRY_TELEMETRY_FILE.parent.mkdir(parents=True, exist_ok=True)
            with CHEMISTRY_TELEMETRY_FILE.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload) + "\n")
        except OSError as exc:
            log.warning("Failed to persist chemistry telemetry: %s", exc)

    def record_performance(
        self,
        metric: str,
        duration_ms: float,
        *,
        domain_id: str | None = None,
        subdomain_id: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        target_ms = PERFORMANCE_TARGETS_MS.get(metric)
        payload = {"metric": metric, "duration_ms": round(duration_ms, 2), "target_ms": target_ms}
        if extra:
            payload.update(extra)
        self.track_event(
            "performance_metric",
            domain_id=domain_id,
            subdomain_id=subdomain_id,
            extra=payload,
        )
        if target_ms is not None and duration_ms > target_ms:
            log.warning(
                "Chemistry performance target missed for %s: %.1f ms > %.1f ms",
                metric,
                duration_ms,
                target_ms,
            )

    def track_search(
        self,
        scope: str,
        query: str,
        duration_ms: float,
        *,
        domain_id: str | None = None,
        subdomain_id: str | None = None,
        result_count: int,
    ) -> None:
        self.track_event(
            "search_used",
            domain_id=domain_id,
            subdomain_id=subdomain_id,
            extra={
                "scope": scope,
                "query": query,
                "duration_ms": round(duration_ms, 2),
                "result_count": result_count,
            },
        )
        self.record_performance(
            "search_response",
            duration_ms,
            domain_id=domain_id,
            subdomain_id=subdomain_id,
            extra={"scope": scope, "result_count": result_count},
        )

    def _load_taxonomy(self) -> None:
        try:
            migration = migrate_taxonomy_payload(load_authoritative_taxonomy_payload())
            taxonomy = build_taxonomy(migration.payload)
            self._validate_launch_handlers(taxonomy)
            self._taxonomy = taxonomy
            self._cache_last_known_good(migration.payload)
            for note in migration.notes:
                log.info(note)
        except Exception as exc:  # noqa: BLE001
            log.warning("Failed to load authoritative chemistry taxonomy: %s", exc)
            cached = self._load_cached_taxonomy()
            if cached is not None:
                self._taxonomy = cached
                self._degraded = True
                self._startup_issues.append(
                    ChemistryStartupIssue(
                        "Chemistry navigation recovered from the last known good taxonomy cache.",
                    )
                )
            else:
                self._taxonomy = empty_taxonomy()
                self._degraded = True
                self._startup_issues.append(
                    ChemistryStartupIssue(
                        "Chemistry navigation started in recovery mode because the taxonomy could not be loaded.",
                    )
                )

        self._startup_issues.extend(self._icon_health_issues(self._taxonomy))

    def _validate_launch_handlers(self, taxonomy: ChemistryTaxonomy) -> None:
        for domain in taxonomy.domains:
            for tool in domain.domain_tools:
                if tool.launch_handler not in LAUNCH_HANDLER_REGISTRY:
                    raise TaxonomyValidationError(
                        f"Domain tool '{tool.tool_id}' references an unknown launch handler '{tool.launch_handler}'."
                    )

    def _load_cached_taxonomy(self) -> ChemistryTaxonomy | None:
        if not LAST_KNOWN_GOOD_TAXONOMY_FILE.exists():
            return None
        try:
            payload = json.loads(LAST_KNOWN_GOOD_TAXONOMY_FILE.read_text(encoding="utf-8"))
            migration = migrate_taxonomy_payload(payload)
            taxonomy = build_taxonomy(migration.payload)
            self._validate_launch_handlers(taxonomy)
            return taxonomy
        except Exception as exc:  # noqa: BLE001
            log.warning("Chemistry taxonomy cache could not be used: %s", exc)
            return None

    def _cache_last_known_good(self, payload: dict[str, Any]) -> None:
        try:
            LAST_KNOWN_GOOD_TAXONOMY_FILE.parent.mkdir(parents=True, exist_ok=True)
            LAST_KNOWN_GOOD_TAXONOMY_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError as exc:
            log.warning("Failed to cache chemistry taxonomy: %s", exc)

    def _icon_health_issues(self, taxonomy: ChemistryTaxonomy) -> list[ChemistryStartupIssue]:
        issues: list[ChemistryStartupIssue] = []
        icon_paths: set[str] = set()
        for domain in taxonomy.domains:
            icon_paths.add(domain.icon_path)
            for tool in domain.domain_tools:
                icon_paths.add(tool.icon_path)
            for subdomain in domain.subdomains:
                icon_paths.add(subdomain.icon_path)

        missing = [
            icon_path
            for icon_path in sorted(icon_paths)
            if not resource_path(*Path(icon_path).parts).exists()
        ]
        if missing:
            issues.append(
                ChemistryStartupIssue(
                    "Some chemistry icons are missing; the dashboard will use text fallbacks where needed.",
                )
            )
            log.warning("Missing chemistry icons: %s", ", ".join(missing))
        return issues

    def _validate_saved_navigation(self) -> None:
        navigation = self._navigation_settings()
        domain_id = navigation.get("last_domain")
        subdomain_id = navigation.get("last_subdomain")
        section = navigation.get("last_content_section")

        invalid = False
        if domain_id is not None and (not isinstance(domain_id, str) or self.get_domain(domain_id) is None):
            invalid = True
        if subdomain_id is not None:
            if not isinstance(domain_id, str) or not isinstance(subdomain_id, str):
                invalid = True
            elif self.get_subdomain(domain_id, subdomain_id) is None:
                invalid = True
        if section is not None and section not in SECTION_ORDER:
            invalid = True

        if invalid:
            self.persist_navigation(last_domain=None, last_subdomain=None, last_content_section=None)
            self._startup_issues.append(
                ChemistryStartupIssue(
                    "Saved chemistry navigation state was invalid and has been reset to the main dashboard.",
                )
            )

    def _navigation_settings(self) -> dict[str, Any]:
        state = load_app_state()
        settings = state.settings.setdefault(DEFAULT_MODULE_ID, {})
        navigation = settings.get(CHEMISTRY_NAVIGATION_SETTINGS_KEY, {})
        if isinstance(navigation, dict):
            return dict(navigation)
        return {}

    @staticmethod
    def _is_enabled(feature_flags: tuple[str, ...]) -> bool:
        return not feature_flags

    @staticmethod
    def _content_matches(entry: ChemistryContentEntry, query: str) -> bool:
        haystacks = [
            entry.title.lower(),
            entry.description.lower(),
            entry.content_id.lower(),
            entry.domain_id.lower(),
            entry.subdomain_id.lower(),
        ]
        haystacks.extend(tag.lower() for tag in entry.tags)
        return any(query in haystack for haystack in haystacks)
