"""Schema migrations for the authoritative chemistry taxonomy payload."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION = "1.1"


@dataclass(slots=True, frozen=True)
class TaxonomyMigrationResult:
    """Normalized taxonomy payload plus migration notes."""

    payload: dict[str, Any]
    notes: tuple[str, ...] = ()
    migrated: bool = False


def _clone(payload: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(payload))


def migrate_taxonomy_payload(payload: dict[str, Any]) -> TaxonomyMigrationResult:
    """
    Normalize the chemistry taxonomy payload to the current schema version.

    The current migration path is intentionally small and conservative so the
    runtime can recover from older payloads or partially-updated caches.
    """
    normalized = _clone(payload)
    notes: list[str] = []
    migrated = False

    metadata = normalized.setdefault("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}
        normalized["metadata"] = metadata
        notes.append("Rebuilt invalid taxonomy metadata block.")
        migrated = True

    schema_version = str(metadata.get("schema_version") or "").strip() or "1.0"

    if schema_version == CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION:
        metadata["schema_version"] = CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION
        return TaxonomyMigrationResult(payload=normalized, notes=tuple(notes), migrated=migrated)

    if schema_version == "1.0":
        for domain in normalized.get("domains", []):
            if not isinstance(domain, dict):
                continue
            tools = domain.get("domain_tools", [])
            if isinstance(tools, str):
                tools = [tools]
            migrated_tools: list[dict[str, Any]] = []
            for ordering_index, tool in enumerate(tools, start=1):
                if isinstance(tool, dict):
                    migrated_tools.append(tool)
                    continue
                if isinstance(tool, str):
                    migrated_tools.append(
                        {
                            "tool_id": tool,
                            "label": tool.replace("_", " ").title(),
                            "icon_path": "assets/icons/periodic_table.svg",
                            "launch_handler": f"open_{tool}",
                            "ordering_index": ordering_index,
                            "feature_flags": [],
                        }
                    )
            domain["domain_tools"] = migrated_tools

        metadata["schema_version"] = CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION
        notes.append(
            "Migrated chemistry taxonomy schema from 1.0 "
            f"to {CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION}."
        )
        migrated = True
        return TaxonomyMigrationResult(payload=normalized, notes=tuple(notes), migrated=migrated)

    raise ValueError(f"Unsupported chemistry taxonomy schema version: {schema_version}")
