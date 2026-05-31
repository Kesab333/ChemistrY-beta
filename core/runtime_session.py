"""In-process runtime flags shared across the ChemistrY desktop session."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from threading import RLock


@dataclass(slots=True)
class SafeModeProfile:
    """Runtime-only safe-mode switches for the current launch."""

    enabled: bool = False
    reduced_animation_interval_ms: int = 33
    minimal_visual_effects: bool = False


@dataclass(slots=True)
class RendererSessionLock:
    """OpenGL usage lock state for the current session."""

    opengl_disabled_for_session: bool = False
    renderer_mode: str = "OpenGL"
    fallback_reason: str | None = None
    render_exception_times: list[float] = field(default_factory=list)


@dataclass(slots=True)
class RuntimeSessionState:
    """Shared session flags used by startup and rendering infrastructure."""

    safe_mode: SafeModeProfile = field(default_factory=SafeModeProfile)
    renderer_lock: RendererSessionLock = field(default_factory=RendererSessionLock)
    startup_started_at: float | None = None
    startup_checkpoints: dict[str, float] = field(default_factory=dict)


_STATE = RuntimeSessionState()
_LOCK = RLock()


def get_runtime_session() -> RuntimeSessionState:
    """Return the mutable singleton runtime state."""
    return _STATE


def mark_startup_time(name: str, timestamp: float | None = None) -> None:
    """Store a named startup timing checkpoint."""
    with _LOCK:
        _STATE.startup_checkpoints[name] = timestamp if timestamp is not None else time.perf_counter()


def enable_safe_mode() -> None:
    """Turn on runtime-only safe mode for this launch."""
    with _LOCK:
        _STATE.safe_mode.enabled = True
        _STATE.safe_mode.reduced_animation_interval_ms = 33
        _STATE.safe_mode.minimal_visual_effects = True
        _STATE.renderer_lock.opengl_disabled_for_session = True
        _STATE.renderer_lock.renderer_mode = "Compatibility"
        if _STATE.renderer_lock.fallback_reason is None:
            _STATE.renderer_lock.fallback_reason = "safe_mode"


def reset_runtime_session() -> None:
    """Reset volatile session flags."""
    global _STATE
    with _LOCK:
        _STATE = RuntimeSessionState()


def lock_renderer_to_compatibility(reason: str) -> None:
    """Permanently disable OpenGL for the current process."""
    with _LOCK:
        _STATE.renderer_lock.opengl_disabled_for_session = True
        _STATE.renderer_lock.renderer_mode = "Compatibility"
        _STATE.renderer_lock.fallback_reason = reason


def set_renderer_mode(mode: str) -> None:
    """Record the currently selected renderer mode."""
    with _LOCK:
        _STATE.renderer_lock.renderer_mode = mode


def note_renderer_exception(*, window_seconds: float = 10.0, threshold: int = 3) -> bool:
    """
    Record a render exception and return True when the failure threshold is met.

    The threshold is checked in a rolling time window to detect unstable drivers.
    """
    with _LOCK:
        now = time.perf_counter()
        kept = [
            moment
            for moment in _STATE.renderer_lock.render_exception_times
            if now - moment <= window_seconds
        ]
        kept.append(now)
        _STATE.renderer_lock.render_exception_times = kept
        return len(kept) >= threshold
