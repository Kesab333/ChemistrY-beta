"""Crash-aware startup guard and first-launch recovery state."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from core.app_storage import get_app_storage_file


STARTUP_GUARD_FILE = get_app_storage_file("startup_guard.json")
SAFE_MODE_THRESHOLD = 3


@dataclass(slots=True)
class StartupGuardState:
    """Persisted state used to detect repeated startup crashes."""

    startup_in_progress: bool = False
    consecutive_startup_failures: int = 0
    safe_mode_pending: bool = False
    last_started_at: str | None = None
    last_completed_at: str | None = None

    @classmethod
    def from_dict(cls, payload: object) -> "StartupGuardState":
        if not isinstance(payload, dict):
            return cls()
        return cls(
            startup_in_progress=bool(payload.get("startup_in_progress", False)),
            consecutive_startup_failures=int(payload.get("consecutive_startup_failures", 0) or 0),
            safe_mode_pending=bool(payload.get("safe_mode_pending", False)),
            last_started_at=payload.get("last_started_at") if isinstance(payload.get("last_started_at"), str) else None,
            last_completed_at=payload.get("last_completed_at") if isinstance(payload.get("last_completed_at"), str) else None,
        )


def _save_state(state: StartupGuardState, path: Path | None = None) -> None:
    target = path or STARTUP_GUARD_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(state), indent=2), encoding="utf-8")


def load_startup_guard(path: Path | None = None) -> StartupGuardState:
    """Load the persisted startup guard state."""
    target = path or STARTUP_GUARD_FILE
    if not target.exists():
        return StartupGuardState()

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return StartupGuardState()
    return StartupGuardState.from_dict(payload)


def begin_startup(started_at: str) -> StartupGuardState:
    """Mark startup as in-progress and detect whether safe mode is required."""
    state = load_startup_guard()
    if state.startup_in_progress:
        state.consecutive_startup_failures += 1
    state.safe_mode_pending = state.consecutive_startup_failures >= SAFE_MODE_THRESHOLD
    state.startup_in_progress = True
    state.last_started_at = started_at
    _save_state(state)
    return state


def abort_startup() -> StartupGuardState:
    """Clear the in-progress flag without treating the launch as a success."""
    state = load_startup_guard()
    state.startup_in_progress = False
    _save_state(state)
    return state


def complete_startup(completed_at: str) -> StartupGuardState:
    """Mark startup as healthy and reset the crash counter."""
    state = load_startup_guard()
    state.startup_in_progress = False
    state.consecutive_startup_failures = 0
    state.safe_mode_pending = False
    state.last_completed_at = completed_at
    _save_state(state)
    return state
