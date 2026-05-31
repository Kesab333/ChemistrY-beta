"""Future-proof registry for chemistry content items outside the core dashboards."""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import RLock
from typing import Callable, Iterable

from modules.chemistry.chemistry_taxonomy import ID_PATTERN


VALID_CONTENT_TYPES = (
    "topics",
    "simulations",
    "experiments",
    "visualizations",
    "datasets",
)


LaunchHandler = Callable[[], tuple[str, object | None] | None]


@dataclass(slots=True, frozen=True)
class ChemistryContentEntry:
    """A single launchable or informational content item in the chemistry hub."""

    content_id: str
    title: str
    domain_id: str
    subdomain_id: str
    content_type: str
    launch_handler: LaunchHandler | None = None
    description: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)


class ChemistryContentRegistry:
    """In-memory registry for chemistry content entries."""

    def __init__(self) -> None:
        self._entries: dict[str, ChemistryContentEntry] = {}
        self._lock = RLock()

    def register(self, entry: ChemistryContentEntry | dict[str, object]) -> ChemistryContentEntry:
        normalized = _normalize_entry(entry)
        with self._lock:
            if normalized.content_id in self._entries:
                raise ValueError(f"Chemistry content '{normalized.content_id}' is already registered.")
            self._entries[normalized.content_id] = normalized
        return normalized

    def all(self) -> list[ChemistryContentEntry]:
        with self._lock:
            return list(self._entries.values())

    def by_subdomain(self, domain_id: str, subdomain_id: str) -> list[ChemistryContentEntry]:
        with self._lock:
            return [
                entry
                for entry in self._entries.values()
                if entry.domain_id == domain_id and entry.subdomain_id == subdomain_id
            ]


_REGISTRY = ChemistryContentRegistry()


def get_chemistry_content_registry() -> ChemistryContentRegistry:
    """Return the process-wide chemistry content registry."""
    return _REGISTRY


def register_chemistry_content(
    entry: ChemistryContentEntry | dict[str, object],
) -> ChemistryContentEntry:
    """Public hook used by future modules to register chemistry content."""
    return _REGISTRY.register(entry)


def _normalize_entry(entry: ChemistryContentEntry | dict[str, object]) -> ChemistryContentEntry:
    if isinstance(entry, ChemistryContentEntry):
        candidate = entry
    else:
        if not isinstance(entry, dict):
            raise TypeError("Chemistry content entry must be a dataclass or mapping.")
        candidate = ChemistryContentEntry(
            content_id=_require_identifier(entry.get("content_id"), "content_id"),
            title=_require_text(entry.get("title"), "title"),
            domain_id=_require_identifier(entry.get("domain_id"), "domain_id"),
            subdomain_id=_require_identifier(entry.get("subdomain_id"), "subdomain_id"),
            content_type=_require_content_type(entry.get("content_type")),
            launch_handler=_require_launch_handler(entry.get("launch_handler")),
            description=str(entry.get("description", "")).strip(),
            tags=_normalize_tags(entry.get("tags", ())),
        )

    _require_identifier(candidate.content_id, "content_id")
    _require_identifier(candidate.domain_id, "domain_id")
    _require_identifier(candidate.subdomain_id, "subdomain_id")
    _require_content_type(candidate.content_type)
    _require_launch_handler(candidate.launch_handler)
    if not candidate.title.strip():
        raise ValueError("Chemistry content title is required.")
    return candidate


def _normalize_tags(raw_tags: object) -> tuple[str, ...]:
    if raw_tags in (None, ""):
        return ()
    if not isinstance(raw_tags, Iterable) or isinstance(raw_tags, (str, bytes)):
        raise ValueError("Chemistry content tags must be an iterable of strings.")
    tags: list[str] = []
    for raw_tag in raw_tags:
        if not isinstance(raw_tag, str) or not raw_tag.strip():
            raise ValueError("Chemistry content tags must contain only non-empty strings.")
        tags.append(raw_tag.strip())
    return tuple(tags)


def _require_identifier(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required.")
    candidate = value.strip()
    if not ID_PATTERN.match(candidate):
        raise ValueError(f"{field_name} must be lowercase snake_case.")
    return candidate


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required.")
    return value.strip()


def _require_content_type(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("content_type is required.")
    candidate = value.strip()
    if candidate not in VALID_CONTENT_TYPES:
        raise ValueError(
            "content_type must be one of: " + ", ".join(VALID_CONTENT_TYPES)
        )
    return candidate


def _require_launch_handler(value: object) -> LaunchHandler | None:
    if value is None:
        return None
    if not callable(value):
        raise ValueError("launch_handler must be callable when provided.")
    return value
