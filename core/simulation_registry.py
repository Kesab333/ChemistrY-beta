"""
core/simulation_registry.py
============================
Data model and central catalogue for simulation plugins.
"""



import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from PyQt6.QtWidgets import QWidget

log = logging.getLogger("ChemistrY.registry")


# ---------------------------------------------------------------------------
# SimulationMeta
# ---------------------------------------------------------------------------

@dataclass
class SimulationMeta:
    """
    Lightweight descriptor for a single simulation plugin.

    Populated by the plugin at registration time; no heavy imports occur
    until the simulation is actually opened by the user.
    """
    id:          str
    title:       str
    domain:      str
    description: str       = ""
    tags:        List[str] = field(default_factory=list)
    difficulty:  int       = 1                # 1 (intro) â€“ 5 (advanced)
    grade:       str       = ""               # e.g., "middle-school", "high-school", "college", "university"
    factory:     Optional[Callable[[], QWidget]] = field(default=None, repr=False)
    icon_path:   Optional[str] = None
    module_id:   str = "chemistry"
    domain_id:   str | None = None
    subdomain_id: str | None = None

    # Runtime metadata â€” set automatically by the registry
    is_favorite: bool = False
    open_count:  int  = 0


# ---------------------------------------------------------------------------
# SimulationRegistry
# ---------------------------------------------------------------------------

class SimulationRegistry:
    """
    Central catalogue of every simulation plugin known to the application.

    simulation register themselves (or are auto-discovered) via
    ``register()``.  The registry is queried by the UI whenever it needs
    to populate lists, search results, or field dashboards.
    """

    def __init__(self) -> None:
        self._simulation: Dict[str, SimulationMeta] = {}
        log.info("SimulationRegistry initialised.")

    # â”€â”€ Registration â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def register(self, meta: SimulationMeta) -> None:
        """Add a simulation descriptor to the catalogue."""
        if meta.id in self._simulation:
            log.warning(
                "Simulation '%s' already registered â€” overwriting.", meta.id
            )
        self._simulation[meta.id] = meta
        log.debug("Registered simulation: %s (%s)", meta.title, meta.domain)

    # â”€â”€ Queries â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def all(self) -> List[SimulationMeta]:
        """Return all registered simulation."""
        return list(self._simulation.values())

    def by_domain(self, domain: str) -> List[SimulationMeta]:
        """Return simulation filtered by domain (e.g., 'physics', 'chemistry')."""
        return [s for s in self._simulation.values() if s.domain == domain]

    def by_id(self, sim_id: str) -> Optional[SimulationMeta]:
        """Return a specific simulation by its unique ID."""
        return self._simulation.get(sim_id)

    def by_grade(self, grade: str) -> List[SimulationMeta]:
        """
        Return simulation filtered by grade level.
        
        Args:
            grade: Grade level string (e.g., "middle-school", "high-school", "college")
            
        Returns:
            List of simulation matching the specified grade level
        """
        grade_lower = grade.lower().strip()
        if not grade_lower:
            return []
            
        return [
            s for s in self._simulation.values()
            if hasattr(s, 'grade') and s.grade and s.grade.lower() == grade_lower
        ]

    def search(self, query: str) -> List[SimulationMeta]:
        """
        Search simulation by title, description, domain, or tags.
        
        Args:
            query: Search string
            
        Returns:
            List of simulation matching the search query
        """
        q = query.lower().strip()
        if not q:
            return self.all()
        return [
            s for s in self._simulation.values()
            if q in s.title.lower()
            or q in s.description.lower()
            or q in s.domain.lower()
            or (s.grade and q in s.grade.lower())
            or any(q in t.lower() for t in s.tags)
        ]

    def favorites(self) -> List[SimulationMeta]:
        """Return all simulation marked as favorites."""
        return [s for s in self._simulation.values() if s.is_favorite]

    def recent(self, n: int = 20) -> List[SimulationMeta]:
        """
        Return the most frequently opened simulation.
        
        Args:
            n: Maximum number of simulation to return
            
        Returns:
            List of simulation sorted by open count (highest first)
        """
        sims = [s for s in self._simulation.values() if s.open_count > 0]
        return sorted(sims, key=lambda s: s.open_count, reverse=True)[:n]

    def by_difficulty(self, level: int) -> List[SimulationMeta]:
        """
        Return simulation filtered by difficulty level.
        
        Args:
            level: Difficulty level (1-5)
            
        Returns:
            List of simulation with the specified difficulty
        """
        return [s for s in self._simulation.values() if s.difficulty == level]

    def domains(self) -> List[str]:
        """Return a list of all unique domains with their counts."""
        seen: Dict[str, int] = {}
        for s in self._simulation.values():
            seen[s.domain] = seen.get(s.domain, 0) + 1
        return list(seen.keys())

    def grades(self) -> List[str]:
        """Return a list of all unique grade levels with their counts."""
        seen: Dict[str, int] = {}
        for s in self._simulation.values():
            if s.grade:
                seen[s.grade] = seen.get(s.grade, 0) + 1
        return list(seen.keys())

    def count(self) -> int:
        """Return the total number of registered simulation."""
        return len(self._simulation)

    def count_by_grade(self, grade: str) -> int:
        """Return the number of simulation for a specific grade level."""
        return len(self.by_grade(grade))

    def toggle_favorite(self, sim_id: str) -> bool:
        """
        Toggle the favorite status of a simulation.
        
        Args:
            sim_id: ID of the simulation
            
        Returns:
            The new favorite status (True if now favorite, False if not)
        """
        sim = self.by_id(sim_id)
        if sim:
            sim.is_favorite = not sim.is_favorite
            log.debug("Toggled favorite for '%s': %s", sim_id, sim.is_favorite)
            return sim.is_favorite
        return False

    def increment_open_count(self, sim_id: str) -> None:
        """Increment the open count for a simulation."""
        sim = self.by_id(sim_id)
        if sim:
            sim.open_count += 1
            log.debug("Incremented open count for '%s': %d", sim_id, sim.open_count)

    def scoped(self, module_id: str = "chemistry") -> "ScopedSimulationRegistry":
        """Return a module-filtered view over the registry."""
        return ScopedSimulationRegistry(self, module_id)


class ScopedSimulationRegistry:
    """Mutable module-filtered view over the shared simulation registry."""

    def __init__(self, registry: SimulationRegistry, module_id: str = "chemistry") -> None:
        self._registry = registry
        self._module_id = module_id

    @property
    def module_id(self) -> str:
        return self._module_id

    def set_module(self, module_id: str) -> None:
        self._module_id = module_id

    def _all(self) -> List[SimulationMeta]:
        return [
            simulation
            for simulation in self._registry.all()
            if simulation.module_id == self._module_id
        ]

    def all(self) -> List[SimulationMeta]:
        return self._all()

    def by_domain(self, domain: str) -> List[SimulationMeta]:
        return [simulation for simulation in self._all() if simulation.domain == domain]

    def by_id(self, sim_id: str) -> Optional[SimulationMeta]:
        simulation = self._registry.by_id(sim_id)
        if simulation and simulation.module_id == self._module_id:
            return simulation
        return None

    def by_grade(self, grade: str) -> List[SimulationMeta]:
        grade_lower = grade.lower().strip()
        if not grade_lower:
            return []
        return [
            simulation
            for simulation in self._all()
            if simulation.grade and simulation.grade.lower() == grade_lower
        ]

    def search(self, query: str) -> List[SimulationMeta]:
        q = query.lower().strip()
        if not q:
            return self._all()
        return [
            simulation
            for simulation in self._all()
            if q in simulation.title.lower()
            or q in simulation.description.lower()
            or q in simulation.domain.lower()
            or (simulation.grade and q in simulation.grade.lower())
            or any(q in tag.lower() for tag in simulation.tags)
        ]

    def favorites(self) -> List[SimulationMeta]:
        return [simulation for simulation in self._all() if simulation.is_favorite]

    def recent(self, n: int = 20) -> List[SimulationMeta]:
        simulations = [simulation for simulation in self._all() if simulation.open_count > 0]
        return sorted(simulations, key=lambda simulation: simulation.open_count, reverse=True)[:n]

    def by_difficulty(self, level: int) -> List[SimulationMeta]:
        return [simulation for simulation in self._all() if simulation.difficulty == level]

    def domains(self) -> List[str]:
        seen: Dict[str, int] = {}
        for simulation in self._all():
            seen[simulation.domain] = seen.get(simulation.domain, 0) + 1
        return list(seen.keys())

    def grades(self) -> List[str]:
        seen: Dict[str, int] = {}
        for simulation in self._all():
            if simulation.grade:
                seen[simulation.grade] = seen.get(simulation.grade, 0) + 1
        return list(seen.keys())

    def count(self) -> int:
        return len(self._all())

    def count_by_grade(self, grade: str) -> int:
        return len(self.by_grade(grade))

    def toggle_favorite(self, sim_id: str) -> bool:
        simulation = self.by_id(sim_id)
        if simulation:
            simulation.is_favorite = not simulation.is_favorite
            return simulation.is_favorite
        return False

    def increment_open_count(self, sim_id: str) -> None:
        simulation = self.by_id(sim_id)
        if simulation:
            simulation.open_count += 1

