"""Offline data and load services for the chemistry periodic-table workflow."""

from __future__ import annotations

import json
import logging
import os
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock
from typing import Any, Callable

from PyQt6.QtCore import QObject, QThread, QTimer, pyqtSignal

from core.app_storage import get_app_storage_file
from core.runtime_session import mark_startup_time
from modules.chemistry.hardware_profile import HardwareProfile, probe_hardware_profile


log = logging.getLogger("ChemistrY.chemistry.periodic_table")

CURRENT_ELEMENT_SCHEMA_VERSION = 1
LOAD_TIMEOUT_MS = 5000
RETRY_DELAYS_MS = (0, 1000, 3000)
SLOW_LOAD_THRESHOLD_MS = 150
CACHE_LIMIT = 10

DATA_ROOT = Path(__file__).resolve().parent / "data" / "periodic_table"
ELEMENTS_DIR = DATA_ROOT / "elements"
CATEGORIES_FILE = DATA_ROOT / "categories.json"
SETTINGS_FILE = get_app_storage_file("settings.json")

REQUIRED_FIELDS = {
    "schema_version",
    "symbol",
    "name",
    "atomic_number",
    "atomic_mass",
    "category",
    "state",
    "electron_configuration",
    "protons",
    "neutrons",
    "electrons",
    "shells",
    "period",
    "group",
    "grid_row",
    "grid_column",
    "series",
}


@dataclass(slots=True)
class PeriodicTableSessionState:
    """Session-only dashboard viewport state."""

    zoom: float = 1.0
    scroll_x: int = 0
    scroll_y: int = 0
    visible_area: tuple[int, int, int, int] | None = None


@dataclass(slots=True)
class ElementLoadFailure:
    """Structured element-load failure used by the UI layer."""

    message: str
    request_id: str
    attempt: int
    timed_out: bool = False


@dataclass(slots=True)
class CategoryDefinitions:
    """In-memory category/state definitions loaded once per runtime."""

    schema_version: int
    categories: dict[str, dict[str, Any]]
    states: dict[str, str]


@dataclass(slots=True)
class LoadRequestState:
    """Mutable state for the currently active element-load request."""

    request_id: str
    identifier: str
    attempt_index: int = 0
    worker: "ElementLoadWorker | None" = None
    timeout_timer: QTimer | None = None
    spinner_timer: QTimer | None = None
    started_at: float = field(default_factory=time.perf_counter)
    cancelled: bool = False


def estimate_export_size(width: int, height: int) -> int:
    """Estimate export output size in bytes for disk-space preflight."""
    return max(1, int(width) * int(height) * 4 + 512 * 1024)


class AtomicSettingsStore:
    """Dedicated chemistry settings persisted outside the main config.json file."""

    DEFAULTS: dict[str, dict[str, Any]] = {
        "periodic_table": {
            "legend_visible": False,
            "last_selected_element": "Fe",
        },
        "atomic_structure": {
            "auto_rotation": True,
            "electron_speed": "medium",
            "display": {
                "nucleus_detail": False,
                "electron_labels": False,
                "shell_labels": False,
                "particle_counts": False,
                "orbit_visibility": True,
            },
            "sound_enabled": True,
            "sound_volume": 0.7,
        },
    }

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or SETTINGS_FILE

    def load(self) -> dict[str, dict[str, Any]]:
        data = json.loads(json.dumps(self.DEFAULTS))
        if not self._path.exists():
            return data
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return data
        if isinstance(payload, dict):
            for section, default_values in data.items():
                loaded = payload.get(section)
                if isinstance(loaded, dict):
                    default_values.update(loaded)
        self._remove_legacy_dashboard_viewport_keys(data)
        return data

    def save(self, payload: dict[str, dict[str, Any]]) -> None:
        normalized = json.loads(json.dumps(payload))
        self._remove_legacy_dashboard_viewport_keys(normalized)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(self._path.suffix + ".tmp")
        tmp_path.write_text(json.dumps(normalized, indent=2), encoding="utf-8")
        os.replace(tmp_path, self._path)

    def get_section(self, section: str) -> dict[str, Any]:
        return self.load().get(section, {}).copy()

    def update_section(self, section: str, values: dict[str, Any]) -> dict[str, dict[str, Any]]:
        payload = self.load()
        payload.setdefault(section, {})
        payload[section].update(values)
        self.save(payload)
        return payload

    def _remove_legacy_dashboard_viewport_keys(self, payload: dict[str, dict[str, Any]]) -> None:
        periodic = payload.setdefault("periodic_table", {})
        periodic.pop("zoom", None)
        periodic.pop("scroll_x", None)
        periodic.pop("scroll_y", None)
        periodic.pop("visible_area", None)


class CategoryDefinitionStore:
    """Category/state definitions loaded once and reused for the app lifetime."""

    def __init__(self) -> None:
        self._definitions: CategoryDefinitions | None = None

    def preload(self) -> CategoryDefinitions:
        if self._definitions is not None:
            return self._definitions

        payload = json.loads(CATEGORIES_FILE.read_text(encoding="utf-8"))
        self._definitions = CategoryDefinitions(
            schema_version=int(payload.get("schema_version", CURRENT_ELEMENT_SCHEMA_VERSION)),
            categories=dict(payload.get("categories", {})),
            states=dict(payload.get("states", {})),
        )
        log.info("Preloaded category definitions from %s", CATEGORIES_FILE)
        return self._definitions

    def get(self) -> CategoryDefinitions:
        return self.preload()


class ElementSchemaMigrator:
    """Versioned migrator for element JSON records."""

    def migrate(self, payload: dict[str, Any]) -> dict[str, Any]:
        version = int(payload.get("schema_version", CURRENT_ELEMENT_SCHEMA_VERSION) or CURRENT_ELEMENT_SCHEMA_VERSION)
        if version == CURRENT_ELEMENT_SCHEMA_VERSION:
            return payload

        migrated = dict(payload)
        try:
            if version < CURRENT_ELEMENT_SCHEMA_VERSION:
                migrated["schema_version"] = CURRENT_ELEMENT_SCHEMA_VERSION
                migrated.setdefault("series", "main")
                migrated.setdefault("period", 1)
                migrated.setdefault("group", 1)
                migrated.setdefault("grid_row", migrated["period"])
                migrated.setdefault("grid_column", migrated["group"])
                log.warning(
                    "Migrated element data schema from v%d to v%d for %s",
                    version,
                    CURRENT_ELEMENT_SCHEMA_VERSION,
                    migrated.get("symbol", "?"),
                )
                return migrated
        except Exception as exc:  # noqa: BLE001
            log.warning("Element schema migration failed for %s: %s", payload.get("symbol", "?"), exc)
            raise

        log.warning(
            "Unsupported element schema v%d for %s",
            version,
            payload.get("symbol", "?"),
        )
        raise ValueError("Unsupported schema version")


class ElementRepository:
    """Schema-aware element repository with bounded LRU caching."""

    def __init__(
        self,
        category_store: CategoryDefinitionStore,
        *,
        cache_limit: int = CACHE_LIMIT,
        migrator: ElementSchemaMigrator | None = None,
    ) -> None:
        self._category_store = category_store
        self._cache_limit = cache_limit
        self._migrator = migrator or ElementSchemaMigrator()
        self._cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._file_index: dict[str, Path] = {}
        self._metadata_cache: list[dict[str, Any]] | None = None
        self._lock = RLock()
        self._build_index()

    def _build_index(self) -> None:
        for path in sorted(ELEMENTS_DIR.glob("*.json")):
            try:
                stem = path.stem
                prefix, symbol = stem.split("_", 1)
                self._file_index[symbol.lower()] = path
                self._file_index[str(int(prefix))] = path
            except ValueError:
                continue

    def list_elements(self) -> list[dict[str, Any]]:
        with self._lock:
            if self._metadata_cache is None:
                items: list[dict[str, Any]] = []
                for path in sorted(ELEMENTS_DIR.glob("*.json")):
                    payload = self._load_payload(path)
                    items.append(payload)
                self._metadata_cache = sorted(items, key=lambda item: int(item["atomic_number"]))
            return [dict(item) for item in self._metadata_cache]

    def search(self, query: str) -> list[dict[str, Any]]:
        text = query.strip().lower()
        if not text:
            return self.list_elements()
        results = []
        for item in self.list_elements():
            if (
                text in str(item["name"]).lower()
                or text == str(item["symbol"]).lower()
                or text == str(item["atomic_number"]).lower()
            ):
                results.append(item)
        return results

    def load_element(self, identifier: str) -> dict[str, Any]:
        with self._lock:
            key = identifier.strip().lower()
            if key in self._cache:
                payload = self._cache.pop(key)
                self._cache[key] = payload
                return dict(payload)

            path = self._file_index.get(key)
            if path is None:
                raise FileNotFoundError(identifier)

            payload = self._load_payload(path)
            cache_key = str(payload["symbol"]).lower()
            self._cache[cache_key] = payload
            self._cache[str(payload["atomic_number"])] = payload
            self._evict_if_needed(current_symbol=cache_key)
            return dict(payload)

    def warmup(self, identifier: str) -> None:
        try:
            self.load_element(identifier)
            log.info("Warmed element cache for %s", identifier)
        except Exception as exc:  # noqa: BLE001
            log.warning("Warmup skipped for %s: %s", identifier, exc)

    def _evict_if_needed(self, *, current_symbol: str) -> None:
        unique_symbols: OrderedDict[str, dict[str, Any]] = OrderedDict()
        for payload in self._cache.values():
            unique_symbols[str(payload["symbol"]).lower()] = payload
        while len(unique_symbols) > self._cache_limit:
            symbol, payload = unique_symbols.popitem(last=False)
            if symbol == current_symbol:
                unique_symbols[symbol] = payload
                break
            self._cache.pop(symbol, None)
            self._cache.pop(str(payload["atomic_number"]), None)
            log.info("Evicted %s from element cache", payload["symbol"])

    def _load_payload(self, path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Element payload must be a JSON object")
        payload = self._migrator.migrate(payload)
        self._validate_payload(payload)
        return payload

    def _validate_payload(self, payload: dict[str, Any]) -> None:
        missing = REQUIRED_FIELDS.difference(payload)
        if missing:
            raise ValueError(f"Missing required fields: {sorted(missing)}")
        categories = self._category_store.get()
        if str(payload["category"]) not in categories.categories:
            raise ValueError(f"Unknown category: {payload['category']}")


class ElementLoadWorker(QThread):
    """Background worker for disk-backed element loading."""

    loaded = pyqtSignal(str, object)
    failed = pyqtSignal(str, str)

    def __init__(self, request_id: str, identifier: str, repo: ElementRepository) -> None:
        super().__init__()
        self._request_id = request_id
        self._identifier = identifier
        self._repo = repo
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        if self._cancelled:
            return
        try:
            payload = self._repo.load_element(self._identifier)
        except Exception as exc:  # noqa: BLE001
            if not self._cancelled:
                self.failed.emit(self._request_id, str(exc))
            return
        if not self._cancelled:
            self.loaded.emit(self._request_id, payload)


class DeferredChemistryStartupWorker(QThread):
    """Post-first-paint chemistry warmup and hardware diagnostics worker."""

    finished_profile = pyqtSignal(object)

    def __init__(self, service: "ChemistryPeriodicTableService") -> None:
        super().__init__(service)
        self._service = service

    def run(self) -> None:
        started_at = time.perf_counter()
        profile = HardwareProfile()
        try:
            self._service.preload_categories()
            self._service.warmup_last_selected_element()
            profile = probe_hardware_profile()
            if profile.opengl_version:
                log.info(
                    "Hardware profile: OpenGL=%s vendor=%s renderer=%s software=%s RAM=%.2f GB GPU=%s MB low_capability=%s",
                    profile.opengl_version,
                    profile.vendor or "unknown",
                    profile.renderer or "unknown",
                    profile.software_renderer,
                    profile.system_ram_gb or 0.0,
                    profile.gpu_memory_mb if profile.gpu_memory_mb is not None else "unknown",
                    profile.low_capability,
                )
            else:
                log.info(
                    "Hardware profile: OpenGL unavailable vendor=%s renderer=%s software=%s RAM=%.2f GB GPU=%s MB low_capability=%s",
                    profile.vendor or "unknown",
                    profile.renderer or "unknown",
                    profile.software_renderer,
                    profile.system_ram_gb or 0.0,
                    profile.gpu_memory_mb if profile.gpu_memory_mb is not None else "unknown",
                    profile.low_capability,
                )
        finally:
            mark_startup_time("hardware_probe", time.perf_counter())
            log.info(
                "Deferred chemistry startup finished in %.1f ms",
                (time.perf_counter() - started_at) * 1000.0,
            )
            self.finished_profile.emit(profile)


class VisibilityAwareRetryController(QObject):
    """Request-scoped retry timers that pause while the app is not visible."""

    def __init__(self, visibility_source: QObject | None = None) -> None:
        super().__init__(visibility_source)
        self._visible = True
        self._timers: dict[str, dict[str, Any]] = {}
        if visibility_source is not None and hasattr(visibility_source, "visibility_changed"):
            visibility_source.visibility_changed.connect(self.set_visible)  # type: ignore[attr-defined]

    def set_visible(self, visible: bool) -> None:
        self._visible = bool(visible)
        now = time.perf_counter()
        for request_id, entry in list(self._timers.items()):
            timer: QTimer = entry["timer"]
            if not self._visible and timer.isActive():
                deadline = entry["deadline"]
                remaining_ms = max(1, int((deadline - now) * 1000.0))
                entry["remaining_ms"] = remaining_ms
                timer.stop()
                log.info("Paused retry timer for %s with %d ms remaining", request_id, remaining_ms)
            elif self._visible and not timer.isActive():
                remaining_ms = int(entry.get("remaining_ms", 0))
                if remaining_ms > 0:
                    entry["deadline"] = time.perf_counter() + remaining_ms / 1000.0
                    timer.start(remaining_ms)
                    log.info("Resumed retry timer for %s with %d ms remaining", request_id, remaining_ms)

    def schedule(self, request_id: str, delay_ms: int, callback: Callable[[], None]) -> None:
        self.cancel(request_id)
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(callback)
        entry = {
            "timer": timer,
            "deadline": time.perf_counter() + delay_ms / 1000.0,
            "remaining_ms": delay_ms,
        }
        self._timers[request_id] = entry
        if self._visible:
            timer.start(delay_ms)

    def cancel(self, request_id: str) -> None:
        entry = self._timers.pop(request_id, None)
        if entry is None:
            return
        timer: QTimer = entry["timer"]
        timer.stop()
        timer.deleteLater()

    def clear(self) -> None:
        for request_id in list(self._timers):
            self.cancel(request_id)


class ElementLoadCoordinator(QObject):
    """Latest-only loader with timeout, retry backoff, and slow-load feedback."""

    load_started = pyqtSignal(str)
    load_slow = pyqtSignal(str)
    load_succeeded = pyqtSignal(str, object)
    load_failed = pyqtSignal(object)

    def __init__(self, repo: ElementRepository, visibility_source: QObject | None = None) -> None:
        super().__init__(visibility_source)
        self._repo = repo
        self._retry_controller = VisibilityAwareRetryController(visibility_source)
        self._request_counter = 0
        self._active: LoadRequestState | None = None

    def load(self, identifier: str) -> str:
        self.cancel_active()
        self._request_counter += 1
        request_id = f"element-load-{self._request_counter}"
        self._active = LoadRequestState(request_id=request_id, identifier=identifier)
        self.load_started.emit(request_id)
        self._start_attempt(0)
        return request_id

    def cancel_active(self) -> None:
        if self._active is None:
            return
        self._active.cancelled = True
        self._retry_controller.cancel(self._active.request_id)
        if self._active.timeout_timer is not None:
            self._active.timeout_timer.stop()
            self._active.timeout_timer.deleteLater()
        if self._active.spinner_timer is not None:
            self._active.spinner_timer.stop()
            self._active.spinner_timer.deleteLater()
        if self._active.worker is not None:
            self._active.worker.cancel()
            self._active.worker.wait(50)
            self._active.worker.deleteLater()
        self._active = None

    def shutdown(self) -> None:
        self.cancel_active()
        self._retry_controller.clear()

    def _start_attempt(self, attempt_index: int) -> None:
        if self._active is None:
            return
        self._active.attempt_index = attempt_index
        request_id = self._active.request_id

        spinner_timer = QTimer(self)
        spinner_timer.setSingleShot(True)
        spinner_timer.setInterval(SLOW_LOAD_THRESHOLD_MS)
        spinner_timer.timeout.connect(lambda rid=request_id: self._emit_slow_if_active(rid))
        self._active.spinner_timer = spinner_timer
        spinner_timer.start()

        worker = ElementLoadWorker(request_id, self._active.identifier, self._repo)
        worker.loaded.connect(self._on_worker_loaded)
        worker.failed.connect(self._on_worker_failed)
        self._active.worker = worker

        timeout_timer = QTimer(self)
        timeout_timer.setSingleShot(True)
        timeout_timer.setInterval(LOAD_TIMEOUT_MS)
        timeout_timer.timeout.connect(lambda rid=request_id: self._on_timeout(rid))
        self._active.timeout_timer = timeout_timer
        timeout_timer.start()

        mark = time.perf_counter()
        worker.start()
        log.info(
            "Started element load %s for %s (attempt %d)",
            request_id,
            self._active.identifier,
            attempt_index + 1,
        )
        self._active.started_at = mark

    def _emit_slow_if_active(self, request_id: str) -> None:
        if self._active is None or self._active.request_id != request_id:
            return
        self.load_slow.emit(request_id)

    def _on_timeout(self, request_id: str) -> None:
        if self._active is None or self._active.request_id != request_id:
            return
        log.warning("Element load %s timed out after %d ms", request_id, LOAD_TIMEOUT_MS)
        if self._active.worker is not None:
            self._active.worker.cancel()
        self._handle_failure("Timeout while loading element data.", timed_out=True)

    def _on_worker_loaded(self, request_id: str, payload: object) -> None:
        if self._active is None or self._active.request_id != request_id:
            return
        elapsed_ms = (time.perf_counter() - self._active.started_at) * 1000.0
        self._teardown_worker()
        log.info("Element load %s finished in %.1f ms", request_id, elapsed_ms)
        self.load_succeeded.emit(request_id, payload)
        self._active = None

    def _on_worker_failed(self, request_id: str, message: str) -> None:
        if self._active is None or self._active.request_id != request_id:
            return
        self._handle_failure(message, timed_out=False)

    def _handle_failure(self, message: str, *, timed_out: bool) -> None:
        if self._active is None:
            return
        request_id = self._active.request_id
        attempt_number = self._active.attempt_index + 1
        self._teardown_worker()
        log.warning(
            "Element load %s failed on attempt %d: %s",
            request_id,
            attempt_number,
            message,
        )
        if attempt_number < len(RETRY_DELAYS_MS):
            next_attempt = self._active.attempt_index + 1
            delay_ms = RETRY_DELAYS_MS[next_attempt]
            self._retry_controller.schedule(
                request_id,
                delay_ms,
                lambda next_attempt=next_attempt: self._start_attempt(next_attempt),
            )
            return

        failure = ElementLoadFailure(
            message="Unable to load element data.",
            request_id=request_id,
            attempt=attempt_number,
            timed_out=timed_out,
        )
        self.load_failed.emit(failure)
        self._active = None

    def _teardown_worker(self) -> None:
        if self._active is None:
            return
        self._retry_controller.cancel(self._active.request_id)
        if self._active.timeout_timer is not None:
            self._active.timeout_timer.stop()
            self._active.timeout_timer.deleteLater()
            self._active.timeout_timer = None
        if self._active.spinner_timer is not None:
            self._active.spinner_timer.stop()
            self._active.spinner_timer.deleteLater()
            self._active.spinner_timer = None
        if self._active.worker is not None:
            self._active.worker.cancel()
            self._active.worker.wait(50)
            self._active.worker.deleteLater()
            self._active.worker = None


class ChemistryPeriodicTableService(QObject):
    """Convenience facade bundling chemistry data, settings, and loading services."""

    def __init__(self, visibility_source: QObject | None = None) -> None:
        super().__init__(visibility_source)
        self.settings_store = AtomicSettingsStore()
        self.category_store = CategoryDefinitionStore()
        self.repo = ElementRepository(self.category_store)
        self.loader = ElementLoadCoordinator(self.repo, visibility_source)
        self._hardware_profile = HardwareProfile()
        self._startup_worker: DeferredChemistryStartupWorker | None = None

    def preload_categories(self) -> CategoryDefinitions:
        return self.category_store.preload()

    def warmup_last_selected_element(self) -> None:
        selected = self.settings_store.get_section("periodic_table").get("last_selected_element", "Fe")
        if isinstance(selected, str) and selected.strip():
            self.repo.warmup(selected.strip())

    def hardware_profile(self) -> HardwareProfile:
        return self._hardware_profile

    def start_deferred_startup(self) -> None:
        if self._startup_worker is not None and self._startup_worker.isRunning():
            return
        worker = DeferredChemistryStartupWorker(self)
        worker.finished_profile.connect(self._on_startup_profile_ready)
        worker.finished.connect(self._on_startup_worker_finished)
        self._startup_worker = worker
        worker.start()

    def _on_startup_profile_ready(self, profile: object) -> None:
        if isinstance(profile, HardwareProfile):
            self._hardware_profile = profile

    def _on_startup_worker_finished(self) -> None:
        if self._startup_worker is None:
            return
        self._startup_worker.deleteLater()
        self._startup_worker = None

    def shutdown(self) -> None:
        self.loader.shutdown()
        if self._startup_worker is not None:
            self._startup_worker.wait(2000)
            if not self._startup_worker.isRunning():
                self._startup_worker.deleteLater()
                self._startup_worker = None
