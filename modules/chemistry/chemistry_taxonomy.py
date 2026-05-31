"""Authoritative chemistry taxonomy and validation helpers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from modules.chemistry.chemistry_taxonomy_migrations import (
    CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION,
)


ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
HEX_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


class TaxonomyValidationError(ValueError):
    """Raised when the chemistry taxonomy payload is invalid."""


@dataclass(slots=True, frozen=True)
class ThemeTokens:
    """Resolved domain-level theme tokens for dashboard rendering."""

    domain_color: str
    accent_color: str
    hover_color: str
    background_color: str


@dataclass(slots=True, frozen=True)
class DomainToolDefinition:
    """Domain-level tool entry rendered above the subdomain grid."""

    tool_id: str
    label: str
    icon_path: str
    launch_handler: str
    ordering_index: int
    feature_flags: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class SubdomainDefinition:
    """Specialized chemistry subdomain."""

    subdomain_id: str
    label: str
    icon_path: str
    ordering_index: int
    feature_flags: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class DomainDefinition:
    """Top-level chemistry domain entry for Dashboard 1."""

    domain_id: str
    domain_label: str
    icon_path: str
    theme_color: str
    ordering_index: int
    theme_tokens: ThemeTokens
    feature_flags: tuple[str, ...] = ()
    domain_tools: tuple[DomainToolDefinition, ...] = ()
    subdomains: tuple[SubdomainDefinition, ...] = ()


@dataclass(slots=True, frozen=True)
class TaxonomyMetadata:
    """Version metadata and tombstones for the taxonomy."""

    taxonomy_version: str
    schema_version: str
    last_updated: str
    retired_ids: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class ChemistryTaxonomy:
    """Validated chemistry taxonomy consumed by the dashboard UI."""

    metadata: TaxonomyMetadata
    domains: tuple[DomainDefinition, ...] = ()

    def get_domain(self, domain_id: str) -> DomainDefinition | None:
        for domain in self.domains:
            if domain.domain_id == domain_id:
                return domain
        return None

    def get_subdomain(self, domain_id: str, subdomain_id: str) -> SubdomainDefinition | None:
        domain = self.get_domain(domain_id)
        if domain is None:
            return None
        for subdomain in domain.subdomains:
            if subdomain.subdomain_id == subdomain_id:
                return subdomain
        return None


def _tool(
    tool_id: str,
    label: str,
    ordering_index: int,
    *,
    icon_path: str = "assets/icons/periodic_table.svg",
    launch_handler: str = "open_periodic_table",
) -> dict[str, Any]:
    return {
        "tool_id": tool_id,
        "label": label,
        "icon_path": icon_path,
        "launch_handler": launch_handler,
        "ordering_index": ordering_index,
        "feature_flags": [],
    }


def _subdomain(
    subdomain_id: str,
    label: str,
    ordering_index: int,
    *,
    icon_path: str = "assets/icons/subdomain.svg",
) -> dict[str, Any]:
    return {
        "subdomain_id": subdomain_id,
        "label": label,
        "icon_path": icon_path,
        "ordering_index": ordering_index,
        "feature_flags": [],
    }


SOURCE_TAXONOMY_PAYLOAD: dict[str, Any] = {
    "metadata": {
        "taxonomy_version": "1.0",
        "schema_version": CURRENT_CHEMISTRY_TAXONOMY_SCHEMA_VERSION,
        "last_updated": "2026-04-06",
        "retired_ids": [],
    },
    "domains": [
        {
            "domain_id": "organic",
            "domain_label": "Organic",
            "icon_path": "assets/icons/organic.svg",
            "theme_color": "#4CAF50",
            "ordering_index": 1,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("hydrocarbons", "Hydrocarbons", 1),
                _subdomain("functional_groups", "Functional Groups", 2),
                _subdomain("isomerism", "Isomerism", 3),
                _subdomain("reaction_mechanisms", "Reaction Mechanisms", 4),
                _subdomain("stereochemistry", "Stereochemistry", 5),
                _subdomain("aromatic_compounds", "Aromatic Compounds", 6),
                _subdomain("alcohols_phenols_and_ethers", "Alcohols, Phenols, and Ethers", 7),
                _subdomain("aldehydes_and_ketones", "Aldehydes and Ketones", 8),
                _subdomain("carboxylic_acids", "Carboxylic Acids", 9),
                _subdomain("amines", "Amines", 10),
                _subdomain("organic_biomolecules", "Biomolecules", 11),
                _subdomain("organic_polymers", "Polymers", 12),
                _subdomain("medicinal_chemistry", "Medicinal Chemistry", 13),
                _subdomain("natural_products", "Natural Products", 14),
                _subdomain("green_organic_chemistry", "Green Organic Chemistry", 15),
            ],
        },
        {
            "domain_id": "inorganic",
            "domain_label": "Inorganic",
            "icon_path": "assets/icons/inorganic.svg",
            "theme_color": "#3F88C5",
            "ordering_index": 2,
            "feature_flags": [],
            "domain_tools": [_tool("periodic_table", "Periodic Table", 1)],
            "subdomains": [
                _subdomain("atomic_structure", "Atomic Structure", 1),
                _subdomain("chemical_bonding", "Chemical Bonding", 2),
                _subdomain("coordination_chemistry", "Coordination Chemistry", 3),
                _subdomain("crystal_field_theory", "Crystal Field Theory", 4),
                _subdomain("solid_state_chemistry", "Solid State Chemistry", 5),
                _subdomain("metallurgy", "Metallurgy", 6),
                _subdomain("organometallic_chemistry", "Organometallic Chemistry", 7),
                _subdomain("bioinorganic_chemistry", "Bioinorganic Chemistry", 8),
                _subdomain("acid_base_chemistry", "Acid-Base Chemistry", 9),
                _subdomain("redox_chemistry", "Redox Chemistry", 10),
                _subdomain("materials_inorganic", "Materials Inorganic", 11),
            ],
        },
        {
            "domain_id": "physical",
            "domain_label": "Physical",
            "icon_path": "assets/icons/physical.svg",
            "theme_color": "#8E44AD",
            "ordering_index": 3,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("thermodynamics", "Thermodynamics", 1),
                _subdomain("chemical_kinetics", "Chemical Kinetics", 2),
                _subdomain("chemical_equilibrium", "Chemical Equilibrium", 3),
                _subdomain("electrochemistry", "Electrochemistry", 4),
                _subdomain("quantum_chemistry", "Quantum Chemistry", 5),
                _subdomain("statistical_mechanics", "Statistical Mechanics", 6),
                _subdomain("surface_chemistry", "Surface Chemistry", 7),
                _subdomain("photochemistry", "Photochemistry", 8),
                _subdomain("physical_spectroscopy", "Spectroscopy", 9),
                _subdomain("transport_phenomena", "Transport Phenomena", 10),
            ],
        },
        {
            "domain_id": "analytical",
            "domain_label": "Analytical",
            "icon_path": "assets/icons/analytical.svg",
            "theme_color": "#E67E22",
            "ordering_index": 4,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("qualitative_analysis", "Qualitative Analysis", 1),
                _subdomain("quantitative_analysis", "Quantitative Analysis", 2),
                _subdomain("titration_methods", "Titration Methods", 3),
                _subdomain("chromatography", "Chromatography", 4),
                _subdomain("analytical_spectroscopy", "Spectroscopy", 5),
                _subdomain("electroanalytical_methods", "Electroanalytical Methods", 6),
                _subdomain("thermal_analysis", "Thermal Analysis", 7),
                _subdomain("mass_spectrometry", "Mass Spectrometry", 8),
                _subdomain("sensor_chemistry", "Sensor Chemistry", 9),
                _subdomain("analytical_data_analysis", "Data Analysis", 10),
            ],
        },
        {
            "domain_id": "biochemistry",
            "domain_label": "Biochemistry",
            "icon_path": "assets/icons/biochemistry.svg",
            "theme_color": "#D64550",
            "ordering_index": 5,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("biochemical_biomolecules", "Biomolecules", 1),
                _subdomain("enzymology", "Enzymology", 2),
                _subdomain("metabolism", "Metabolism", 3),
                _subdomain("molecular_biology", "Molecular Biology", 4),
                _subdomain("dna_and_rna", "DNA and RNA", 5),
                _subdomain("protein_structure", "Protein Structure", 6),
                _subdomain("bioenergetics", "Bioenergetics", 7),
                _subdomain("biotechnology", "Biotechnology", 8),
                _subdomain("clinical_biochemistry", "Clinical Biochemistry", 9),
                _subdomain("immunochemistry", "Immunochemistry", 10),
            ],
        },
        {
            "domain_id": "materials",
            "domain_label": "Materials",
            "icon_path": "assets/icons/materials.svg",
            "theme_color": "#16A085",
            "ordering_index": 6,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("nanomaterials", "Nanomaterials", 1),
                _subdomain("materials_polymers", "Polymers", 2),
                _subdomain("ceramics", "Ceramics", 3),
                _subdomain("composite_materials", "Composite Materials", 4),
                _subdomain("electronic_materials", "Electronic Materials", 5),
                _subdomain("magnetic_materials", "Magnetic Materials", 6),
                _subdomain("optical_materials", "Optical Materials", 7),
                _subdomain("energy_materials", "Energy Materials", 8),
                _subdomain("biomaterials", "Biomaterials", 9),
                _subdomain("smart_materials", "Smart Materials", 10),
            ],
        },
        {
            "domain_id": "environmental",
            "domain_label": "Environmental",
            "icon_path": "assets/icons/environmental.svg",
            "theme_color": "#27AE60",
            "ordering_index": 7,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("atmospheric_chemistry", "Atmospheric Chemistry", 1),
                _subdomain("water_chemistry", "Water Chemistry", 2),
                _subdomain("soil_chemistry", "Soil Chemistry", 3),
                _subdomain("pollution_chemistry", "Pollution Chemistry", 4),
                _subdomain("waste_management", "Waste Management", 5),
                _subdomain("environmental_green_chemistry", "Green Chemistry", 6),
                _subdomain("environmental_toxicology", "Environmental Toxicology", 7),
                _subdomain("climate_chemistry", "Climate Chemistry", 8),
                _subdomain("biogeochemical_cycles", "Biogeochemical Cycles", 9),
                _subdomain("environmental_monitoring", "Environmental Monitoring", 10),
            ],
        },
        {
            "domain_id": "industrial",
            "domain_label": "Industrial",
            "icon_path": "assets/icons/industrial.svg",
            "theme_color": "#9B59B6",
            "ordering_index": 8,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("chemical_manufacturing", "Chemical Manufacturing", 1),
                _subdomain("petrochemicals", "Petrochemicals", 2),
                _subdomain("industrial_polymer_production", "Polymer Production", 3),
                _subdomain("fertilizer_industry", "Fertilizer Industry", 4),
                _subdomain("cement_industry", "Cement Industry", 5),
                _subdomain("pharmaceutical_industry", "Pharmaceutical Industry", 6),
                _subdomain("process_engineering", "Process Engineering", 7),
                _subdomain("industrial_catalysis", "Catalysis", 8),
                _subdomain("industrial_safety", "Industrial Safety", 9),
                _subdomain("quality_control", "Quality Control", 10),
            ],
        },
        {
            "domain_id": "computational",
            "domain_label": "Computational",
            "icon_path": "assets/icons/computational.svg",
            "theme_color": "#2980B9",
            "ordering_index": 9,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("molecular_modeling", "Molecular Modeling", 1),
                _subdomain("quantum_simulations", "Quantum Simulations", 2),
                _subdomain("molecular_dynamics", "Molecular Dynamics", 3),
                _subdomain("density_functional_theory", "Density Functional Theory", 4),
                _subdomain("drug_design", "Drug Design", 5),
                _subdomain("reaction_simulation", "Reaction Simulation", 6),
                _subdomain("materials_simulation", "Materials Simulation", 7),
                _subdomain("ai_in_chemistry", "AI in Chemistry", 8),
                _subdomain("chemistry_visualization_tools", "Visualization Tools", 9),
                _subdomain("chemistry_data_science", "Data Science", 10),
            ],
        },
        {
            "domain_id": "nuclear",
            "domain_label": "Nuclear",
            "icon_path": "assets/icons/nuclear.svg",
            "theme_color": "#C0392B",
            "ordering_index": 10,
            "feature_flags": [],
            "domain_tools": [],
            "subdomains": [
                _subdomain("radioactivity", "Radioactivity", 1),
                _subdomain("nuclear_reactions", "Nuclear Reactions", 2),
                _subdomain("nuclear_structure", "Nuclear Structure", 3),
                _subdomain("nuclear_energy", "Nuclear Energy", 4),
                _subdomain("radiation_chemistry", "Radiation Chemistry", 5),
                _subdomain("nuclear_medicine", "Nuclear Medicine", 6),
                _subdomain("radiochemistry", "Radiochemistry", 7),
                _subdomain("nuclear_safety", "Nuclear Safety", 8),
                _subdomain("isotope_chemistry", "Isotope Chemistry", 9),
                _subdomain("nuclear_waste_management", "Nuclear Waste Management", 10),
            ],
        },
    ],
}


def load_authoritative_taxonomy_payload() -> dict[str, Any]:
    """Return a deep copy of the authoritative chemistry taxonomy payload."""
    return json.loads(json.dumps(SOURCE_TAXONOMY_PAYLOAD))


def empty_taxonomy() -> ChemistryTaxonomy:
    """Return a valid empty taxonomy used as a recovery fallback."""
    metadata_payload = SOURCE_TAXONOMY_PAYLOAD["metadata"]
    return ChemistryTaxonomy(
        metadata=TaxonomyMetadata(
            taxonomy_version=str(metadata_payload["taxonomy_version"]),
            schema_version=str(metadata_payload["schema_version"]),
            last_updated=str(metadata_payload["last_updated"]),
            retired_ids=tuple(metadata_payload.get("retired_ids", [])),
        ),
        domains=(),
    )


def build_taxonomy(payload: dict[str, Any]) -> ChemistryTaxonomy:
    """Validate and normalize a raw chemistry taxonomy payload."""
    metadata_payload = payload.get("metadata")
    if not isinstance(metadata_payload, dict):
        raise TaxonomyValidationError("Chemistry taxonomy metadata block is missing.")

    retired_ids = _normalize_id_list(metadata_payload.get("retired_ids", []), field_name="retired_ids")
    metadata = TaxonomyMetadata(
        taxonomy_version=_require_text(metadata_payload.get("taxonomy_version"), "metadata.taxonomy_version"),
        schema_version=_require_text(metadata_payload.get("schema_version"), "metadata.schema_version"),
        last_updated=_require_text(metadata_payload.get("last_updated"), "metadata.last_updated"),
        retired_ids=retired_ids,
    )

    domains_payload = payload.get("domains")
    if not isinstance(domains_payload, list):
        raise TaxonomyValidationError("Chemistry taxonomy domains must be a list.")

    seen_global_ids = set(retired_ids)
    seen_domain_order: set[int] = set()
    domains: list[DomainDefinition] = []

    for domain_payload in domains_payload:
        if not isinstance(domain_payload, dict):
            raise TaxonomyValidationError("Each chemistry domain must be a mapping.")
        domain_id = _require_identifier(domain_payload.get("domain_id"), "domain_id")
        ordering_index = _require_ordering_index(domain_payload.get("ordering_index"), f"{domain_id}.ordering_index")
        if domain_id in seen_global_ids:
            raise TaxonomyValidationError(f"Domain ID '{domain_id}' is duplicated or retired.")
        if ordering_index in seen_domain_order:
            raise TaxonomyValidationError(
                f"Duplicate domain ordering_index '{ordering_index}' is not allowed."
            )
        seen_global_ids.add(domain_id)
        seen_domain_order.add(ordering_index)

        tools = _build_domain_tools(domain_id, domain_payload.get("domain_tools", []), seen_global_ids)
        subdomains = _build_subdomains(domain_id, domain_payload.get("subdomains", []), seen_global_ids)
        theme_color = _require_hex(domain_payload.get("theme_color"), f"{domain_id}.theme_color")
        domains.append(
            DomainDefinition(
                domain_id=domain_id,
                domain_label=_require_text(domain_payload.get("domain_label"), f"{domain_id}.domain_label"),
                icon_path=_require_text(domain_payload.get("icon_path"), f"{domain_id}.icon_path"),
                theme_color=theme_color,
                ordering_index=ordering_index,
                theme_tokens=build_theme_tokens(theme_color),
                feature_flags=_normalize_string_list(domain_payload.get("feature_flags", []), f"{domain_id}.feature_flags"),
                domain_tools=tools,
                subdomains=subdomains,
            )
        )

    return ChemistryTaxonomy(metadata=metadata, domains=tuple(sorted(domains, key=lambda item: item.ordering_index)))


def build_theme_tokens(domain_color: str) -> ThemeTokens:
    """Return standardized theme tokens from a base domain color."""
    return ThemeTokens(
        domain_color=domain_color,
        accent_color=_mix_hex(domain_color, "#FFFFFF", 0.12),
        hover_color=_mix_hex(domain_color, "#FFFFFF", 0.24),
        background_color=_mix_hex(domain_color, "#0E0E11", 0.82),
    )


def _build_domain_tools(
    domain_id: str,
    raw_tools: Any,
    seen_global_ids: set[str],
) -> tuple[DomainToolDefinition, ...]:
    if not isinstance(raw_tools, list):
        raise TaxonomyValidationError(f"Domain '{domain_id}' domain_tools must be a list.")
    seen_ordering: set[int] = set()
    tools: list[DomainToolDefinition] = []
    for tool_payload in raw_tools:
        if not isinstance(tool_payload, dict):
            raise TaxonomyValidationError(f"Domain '{domain_id}' contains an invalid domain tool.")
        tool_id = _require_identifier(tool_payload.get("tool_id"), f"{domain_id}.tool_id")
        ordering_index = _require_ordering_index(tool_payload.get("ordering_index"), f"{tool_id}.ordering_index")
        if tool_id in seen_global_ids:
            raise TaxonomyValidationError(f"Domain tool ID '{tool_id}' is duplicated or retired.")
        if ordering_index in seen_ordering:
            raise TaxonomyValidationError(
                f"Duplicate tool ordering_index '{ordering_index}' in domain '{domain_id}'."
            )
        seen_global_ids.add(tool_id)
        seen_ordering.add(ordering_index)
        tools.append(
            DomainToolDefinition(
                tool_id=tool_id,
                label=_require_text(tool_payload.get("label"), f"{tool_id}.label"),
                icon_path=_require_text(tool_payload.get("icon_path"), f"{tool_id}.icon_path"),
                launch_handler=_require_text(tool_payload.get("launch_handler"), f"{tool_id}.launch_handler"),
                ordering_index=ordering_index,
                feature_flags=_normalize_string_list(tool_payload.get("feature_flags", []), f"{tool_id}.feature_flags"),
            )
        )
    return tuple(sorted(tools, key=lambda item: item.ordering_index))


def _build_subdomains(
    domain_id: str,
    raw_subdomains: Any,
    seen_global_ids: set[str],
) -> tuple[SubdomainDefinition, ...]:
    if not isinstance(raw_subdomains, list):
        raise TaxonomyValidationError(f"Domain '{domain_id}' subdomains must be a list.")
    seen_ordering: set[int] = set()
    subdomains: list[SubdomainDefinition] = []
    for subdomain_payload in raw_subdomains:
        if not isinstance(subdomain_payload, dict):
            raise TaxonomyValidationError(f"Domain '{domain_id}' contains an invalid subdomain.")
        subdomain_id = _require_identifier(subdomain_payload.get("subdomain_id"), f"{domain_id}.subdomain_id")
        ordering_index = _require_ordering_index(
            subdomain_payload.get("ordering_index"),
            f"{subdomain_id}.ordering_index",
        )
        if subdomain_id in seen_global_ids:
            raise TaxonomyValidationError(f"Subdomain ID '{subdomain_id}' is duplicated or retired.")
        if ordering_index in seen_ordering:
            raise TaxonomyValidationError(
                f"Duplicate subdomain ordering_index '{ordering_index}' in domain '{domain_id}'."
            )
        seen_global_ids.add(subdomain_id)
        seen_ordering.add(ordering_index)
        subdomains.append(
            SubdomainDefinition(
                subdomain_id=subdomain_id,
                label=_require_text(subdomain_payload.get("label"), f"{subdomain_id}.label"),
                icon_path=_require_text(subdomain_payload.get("icon_path"), f"{subdomain_id}.icon_path"),
                ordering_index=ordering_index,
                feature_flags=_normalize_string_list(
                    subdomain_payload.get("feature_flags", []),
                    f"{subdomain_id}.feature_flags",
                ),
            )
        )
    return tuple(sorted(subdomains, key=lambda item: item.ordering_index))


def _normalize_id_list(raw_ids: Any, *, field_name: str) -> tuple[str, ...]:
    values = _normalize_string_list(raw_ids, field_name)
    if len(values) != len(set(values)):
        raise TaxonomyValidationError(f"{field_name} contains duplicate identifiers.")
    return values


def _normalize_string_list(value: Any, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise TaxonomyValidationError(f"{field_name} must be a list of strings.")
    items: list[str] = []
    for raw_item in value:
        if not isinstance(raw_item, str) or not raw_item.strip():
            raise TaxonomyValidationError(f"{field_name} must only contain non-empty strings.")
        items.append(raw_item.strip())
    return tuple(items)


def _require_identifier(value: Any, field_name: str) -> str:
    text = _require_text(value, field_name)
    if not ID_PATTERN.match(text):
        raise TaxonomyValidationError(
            f"{field_name} must be lowercase snake_case and immutable once released."
        )
    return text


def _require_text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TaxonomyValidationError(f"{field_name} is required.")
    return value.strip()


def _require_ordering_index(value: Any, field_name: str) -> int:
    if not isinstance(value, int) or value <= 0:
        raise TaxonomyValidationError(f"{field_name} must be a positive integer.")
    return value


def _require_hex(value: Any, field_name: str) -> str:
    text = _require_text(value, field_name)
    if not HEX_PATTERN.match(text):
        raise TaxonomyValidationError(f"{field_name} must be a 6-digit hex color.")
    return text


def _mix_hex(primary: str, secondary: str, alpha: float) -> str:
    alpha = max(0.0, min(alpha, 1.0))
    p_r, p_g, p_b = _hex_to_rgb(primary)
    s_r, s_g, s_b = _hex_to_rgb(secondary)
    return "#{:02X}{:02X}{:02X}".format(
        round(p_r * (1 - alpha) + s_r * alpha),
        round(p_g * (1 - alpha) + s_g * alpha),
        round(p_b * (1 - alpha) + s_b * alpha),
    )


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    color = value.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
