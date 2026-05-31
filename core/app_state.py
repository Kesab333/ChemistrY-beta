"""Persistent local state used for session UX, offline access, heartbeat, and updates."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from core.app_storage import get_app_storage_file
from modules.app_registry import DEFAULT_MODULE_ID, get_module


STATE_FILE = get_app_storage_file("config.json")
OFFLINE_GRACE_HOURS = 168
SUPPORT_EMAIL = "chemistry.support@gmail.com"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.strip()
    if not normalized:
        return None
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _to_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat()


def _as_optional_string(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _as_optional_bool(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _as_optional_int(value: Any) -> int | None:
    return value if isinstance(value, int) else None


def _normalize_module_id(module_id: Any) -> str:
    return DEFAULT_MODULE_ID


@dataclass(slots=True)
class UpdateSnapshot:
    current_version: str = ""
    latest_version: str = ""
    update_available: bool = False
    is_mandatory: bool = False
    download_url: str = ""
    release_notes: str = ""
    checked_at: str | None = None
    error_message: str | None = None

    @classmethod
    def from_dict(cls, payload: Any) -> "UpdateSnapshot":
        if not isinstance(payload, dict):
            return cls()
        return cls(
            current_version=str(payload.get("current_version", "")),
            latest_version=str(payload.get("latest_version", "")),
            update_available=bool(payload.get("update_available", False)),
            is_mandatory=bool(payload.get("is_mandatory", False)),
            download_url=str(payload.get("download_url", "")),
            release_notes=str(payload.get("release_notes", "")),
            checked_at=_as_optional_string(payload.get("checked_at")),
            error_message=_as_optional_string(payload.get("error_message")),
        )


@dataclass(slots=True)
class ApplicationRuntimeState:
    user_email: str | None = None
    device_id: str | None = None
    access_granted: bool | None = None
    access_message: str | None = None
    license_status: str | None = None
    license_type: str | None = None
    license_expires_at: str | None = None
    days_remaining: int | None = None
    current_device_name: str | None = None
    device_changes_used: int | None = None
    max_device_changes: int | None = None
    remaining_device_changes: int | None = None
    last_five_day_warning_at: str | None = None
    final_warning_shown_at: str | None = None
    final_warning_pending: bool = False
    last_verified_at: str | None = None
    last_online_check_at: str | None = None
    last_heartbeat_at: str | None = None
    update: UpdateSnapshot = field(default_factory=UpdateSnapshot)

    @classmethod
    def from_dict(cls, payload: Any) -> "ApplicationRuntimeState":
        if not isinstance(payload, dict):
            return cls()
        return cls(
            user_email=_as_optional_string(payload.get("user_email")),
            device_id=_as_optional_string(payload.get("device_id")),
            access_granted=_as_optional_bool(payload.get("access_granted")),
            access_message=_as_optional_string(payload.get("access_message")),
            license_status=_as_optional_string(payload.get("license_status")),
            license_type=_as_optional_string(payload.get("license_type")),
            license_expires_at=_as_optional_string(payload.get("license_expires_at")),
            days_remaining=_as_optional_int(payload.get("days_remaining")),
            current_device_name=_as_optional_string(payload.get("current_device_name")),
            device_changes_used=_as_optional_int(payload.get("device_changes_used")),
            max_device_changes=_as_optional_int(payload.get("max_device_changes")),
            remaining_device_changes=_as_optional_int(payload.get("remaining_device_changes")),
            last_five_day_warning_at=_as_optional_string(payload.get("last_five_day_warning_at")),
            final_warning_shown_at=_as_optional_string(payload.get("final_warning_shown_at")),
            final_warning_pending=bool(payload.get("final_warning_pending", False)),
            last_verified_at=_as_optional_string(payload.get("last_verified_at")),
            last_online_check_at=_as_optional_string(payload.get("last_online_check_at")),
            last_heartbeat_at=_as_optional_string(payload.get("last_heartbeat_at")),
            update=UpdateSnapshot.from_dict(payload.get("update")),
        )


@dataclass(slots=True)
class LocalAppState:
    theme_preference: str = "light"
    active_application: str = DEFAULT_MODULE_ID
    settings: dict[str, dict[str, Any]] = field(default_factory=dict)
    applications: dict[str, ApplicationRuntimeState] = field(default_factory=dict)

    # Legacy mirrors kept for backward compatibility with existing callers.
    user_email: str | None = None
    device_id: str | None = None
    access_granted: bool | None = None
    access_message: str | None = None
    license_status: str | None = None
    license_type: str | None = None
    license_expires_at: str | None = None
    days_remaining: int | None = None
    current_device_name: str | None = None
    device_changes_used: int | None = None
    max_device_changes: int | None = None
    remaining_device_changes: int | None = None
    last_five_day_warning_at: str | None = None
    final_warning_shown_at: str | None = None
    final_warning_pending: bool = False
    last_verified_at: str | None = None
    last_online_check_at: str | None = None
    last_heartbeat_at: str | None = None
    update: UpdateSnapshot = field(default_factory=UpdateSnapshot)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "LocalAppState":
        settings = _normalize_settings(payload.get("settings"))
        applications = _normalize_applications(payload.get("applications"))
        if DEFAULT_MODULE_ID not in applications:
            applications[DEFAULT_MODULE_ID] = ApplicationRuntimeState.from_dict(payload)

        state = cls(
            theme_preference=str(payload.get("theme_preference") or "light"),
            active_application=_normalize_module_id(payload.get("active_application")),
            settings=settings,
            applications=applications,
        )
        _sync_legacy_fields(state)
        return state


def _normalize_settings(payload: Any) -> dict[str, dict[str, Any]]:
    settings: dict[str, dict[str, Any]] = {}
    if isinstance(payload, dict):
        for namespace, values in payload.items():
            if not isinstance(namespace, str) or not isinstance(values, dict):
                continue
            normalized_namespace = DEFAULT_MODULE_ID
            if namespace == DEFAULT_MODULE_ID:
                settings[normalized_namespace] = dict(values)
                continue
            settings.setdefault(normalized_namespace, {}).update(dict(values))
    settings.setdefault(DEFAULT_MODULE_ID, {})
    return settings


def _normalize_applications(payload: Any) -> dict[str, ApplicationRuntimeState]:
    applications: dict[str, ApplicationRuntimeState] = {}
    if isinstance(payload, dict):
        for module_id, values in payload.items():
            if not isinstance(module_id, str):
                continue
            normalized_module_id = _normalize_module_id(module_id)
            snapshot = ApplicationRuntimeState.from_dict(values)
            if normalized_module_id == DEFAULT_MODULE_ID and module_id == DEFAULT_MODULE_ID:
                applications[normalized_module_id] = snapshot
                continue
            applications.setdefault(normalized_module_id, snapshot)
    return applications


def _ensure_application_state(
    state: LocalAppState,
    module_id: str = DEFAULT_MODULE_ID,
) -> ApplicationRuntimeState:
    normalized_module_id = _normalize_module_id(module_id)
    snapshot = state.applications.get(normalized_module_id)
    if snapshot is None:
        snapshot = ApplicationRuntimeState()
        state.applications[normalized_module_id] = snapshot
    return snapshot


def _sync_legacy_fields(state: LocalAppState) -> None:
    state.settings.setdefault(DEFAULT_MODULE_ID, {})
    active_state = _ensure_application_state(state, DEFAULT_MODULE_ID)
    state.active_application = DEFAULT_MODULE_ID
    state.user_email = active_state.user_email
    state.device_id = active_state.device_id
    state.access_granted = active_state.access_granted
    state.access_message = active_state.access_message
    state.license_status = active_state.license_status
    state.license_type = active_state.license_type
    state.license_expires_at = active_state.license_expires_at
    state.days_remaining = active_state.days_remaining
    state.current_device_name = active_state.current_device_name
    state.device_changes_used = active_state.device_changes_used
    state.max_device_changes = active_state.max_device_changes
    state.remaining_device_changes = active_state.remaining_device_changes
    state.last_five_day_warning_at = active_state.last_five_day_warning_at
    state.final_warning_shown_at = active_state.final_warning_shown_at
    state.final_warning_pending = active_state.final_warning_pending
    state.last_verified_at = active_state.last_verified_at
    state.last_online_check_at = active_state.last_online_check_at
    state.last_heartbeat_at = active_state.last_heartbeat_at
    state.update = active_state.update


def get_application_state(
    state: LocalAppState,
    module_id: str = DEFAULT_MODULE_ID,
) -> ApplicationRuntimeState:
    """Return the runtime snapshot for a specific module."""
    return _ensure_application_state(state, module_id)


def load_application_state(module_id: str = DEFAULT_MODULE_ID) -> ApplicationRuntimeState:
    """Load only the runtime snapshot for a specific module."""
    return get_application_state(load_app_state(), module_id)


def load_app_state(path: Path | None = None) -> LocalAppState:
    """Load the persisted desktop client state."""
    state_path = path or STATE_FILE
    if not state_path.exists():
        state = LocalAppState()
        _sync_legacy_fields(state)
        return state

    try:
        payload = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        state = LocalAppState()
        _sync_legacy_fields(state)
        return state

    if not isinstance(payload, dict):
        state = LocalAppState()
        _sync_legacy_fields(state)
        return state
    return LocalAppState.from_dict(payload)


def save_app_state(state: LocalAppState, path: Path | None = None) -> None:
    """Persist the current desktop client state."""
    state_path = path or STATE_FILE
    state_path.parent.mkdir(parents=True, exist_ok=True)
    _sync_legacy_fields(state)
    state_path.write_text(json.dumps(asdict(state), indent=2), encoding="utf-8")


def set_active_application(module_id: str) -> LocalAppState:
    """Persist the current top-level application selection."""
    state = load_app_state()
    normalized_module_id = _normalize_module_id(module_id)
    state.active_application = normalized_module_id
    ensure_settings_namespace(get_module(normalized_module_id).settings_namespace, state=state)
    save_app_state(state)
    return state


def ensure_settings_namespace(
    namespace: str,
    *,
    state: LocalAppState | None = None,
) -> dict[str, Any]:
    """Ensure an application settings namespace exists and return it."""
    target_state = state or load_app_state()
    normalized_namespace = DEFAULT_MODULE_ID
    namespace_state = target_state.settings.setdefault(normalized_namespace, {})
    if state is None:
        save_app_state(target_state)
    return namespace_state


def update_theme_preference(theme_preference: str) -> LocalAppState:
    """Save the selected theme preference and return the updated state."""
    state = load_app_state()
    state.theme_preference = theme_preference
    save_app_state(state)
    return state


def clear_auth_state(
    *,
    keep_update: bool = True,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Clear cached authentication and verification details after logout."""
    state = load_app_state()
    snapshot = ApplicationRuntimeState()
    previous = _ensure_application_state(state, module_id)
    if keep_update:
        snapshot.update = previous.update
    state.applications[_normalize_module_id(module_id)] = snapshot
    save_app_state(state)
    return state


def record_license_success(
    *,
    user_email: str | None,
    device_id: str,
    license_expires_at: str | None,
    license_status: str = "active",
    license_type: str | None = None,
    days_remaining: int | None = None,
    current_device_name: str | None = None,
    device_changes_used: int | None = None,
    max_device_changes: int | None = None,
    remaining_device_changes: int | None = None,
    message: str,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Persist a successful online license verification."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    now_iso = _to_iso(_utc_now())
    previous_expiry = snapshot.license_expires_at
    snapshot.user_email = user_email
    snapshot.device_id = device_id
    snapshot.access_granted = True
    snapshot.access_message = message
    snapshot.license_status = license_status
    snapshot.license_type = license_type
    snapshot.license_expires_at = license_expires_at
    snapshot.days_remaining = days_remaining
    if current_device_name is not None:
        snapshot.current_device_name = current_device_name
    if device_changes_used is not None:
        snapshot.device_changes_used = device_changes_used
    if max_device_changes is not None:
        snapshot.max_device_changes = max_device_changes
    if remaining_device_changes is not None:
        snapshot.remaining_device_changes = remaining_device_changes
    if previous_expiry != license_expires_at:
        snapshot.last_five_day_warning_at = None
        snapshot.final_warning_shown_at = None
    expiry = _parse_datetime(license_expires_at)
    snapshot.final_warning_pending = expiry is not None and expiry > _utc_now()
    snapshot.last_verified_at = now_iso
    snapshot.last_online_check_at = now_iso
    save_app_state(state)
    return state


def record_license_failure(
    *,
    user_email: str | None,
    device_id: str,
    license_expires_at: str | None,
    license_status: str = "expired",
    license_type: str | None = None,
    days_remaining: int | None = None,
    current_device_name: str | None = None,
    device_changes_used: int | None = None,
    max_device_changes: int | None = None,
    remaining_device_changes: int | None = None,
    message: str,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Persist an online license denial so offline mode cannot bypass it."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    now_iso = _to_iso(_utc_now())
    snapshot.user_email = user_email
    snapshot.device_id = device_id
    snapshot.access_granted = False
    snapshot.access_message = message
    snapshot.license_status = license_status
    snapshot.license_type = license_type
    snapshot.license_expires_at = license_expires_at
    snapshot.days_remaining = days_remaining
    if current_device_name is not None:
        snapshot.current_device_name = current_device_name
    if device_changes_used is not None:
        snapshot.device_changes_used = device_changes_used
    if max_device_changes is not None:
        snapshot.max_device_changes = max_device_changes
    if remaining_device_changes is not None:
        snapshot.remaining_device_changes = remaining_device_changes
    snapshot.final_warning_pending = False
    snapshot.last_online_check_at = now_iso
    snapshot.last_verified_at = None
    save_app_state(state)
    return state


def record_heartbeat_success(
    *,
    device_id: str,
    license_expires_at: str | None,
    license_status: str,
    license_type: str,
    days_remaining: int | None,
    current_device_name: str | None = None,
    device_changes_used: int | None = None,
    max_device_changes: int | None = None,
    remaining_device_changes: int | None = None,
    message: str,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Persist a successful heartbeat check."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    now_iso = _to_iso(_utc_now())
    previous_expiry = snapshot.license_expires_at
    snapshot.device_id = device_id
    snapshot.access_granted = True
    snapshot.access_message = message
    snapshot.license_status = license_status
    snapshot.license_type = license_type
    snapshot.license_expires_at = license_expires_at
    snapshot.days_remaining = days_remaining
    if current_device_name is not None:
        snapshot.current_device_name = current_device_name
    if device_changes_used is not None:
        snapshot.device_changes_used = device_changes_used
    if max_device_changes is not None:
        snapshot.max_device_changes = max_device_changes
    if remaining_device_changes is not None:
        snapshot.remaining_device_changes = remaining_device_changes
    if previous_expiry != license_expires_at:
        snapshot.last_five_day_warning_at = None
        snapshot.final_warning_shown_at = None
    expiry = _parse_datetime(license_expires_at)
    snapshot.final_warning_pending = expiry is not None and expiry > _utc_now()
    snapshot.last_verified_at = now_iso
    snapshot.last_online_check_at = now_iso
    snapshot.last_heartbeat_at = now_iso
    save_app_state(state)
    return state


def record_update_result(
    *,
    current_version: str,
    latest_version: str,
    update_available: bool,
    is_mandatory: bool,
    download_url: str,
    release_notes: str,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Persist the latest known update state from the backend."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    snapshot.update = UpdateSnapshot(
        current_version=current_version,
        latest_version=latest_version,
        update_available=update_available,
        is_mandatory=is_mandatory,
        download_url=download_url,
        release_notes=release_notes,
        checked_at=_to_iso(_utc_now()),
        error_message=None,
    )
    save_app_state(state)
    return state


def record_update_error(
    message: str,
    *,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Persist the last update-check error without discarding previous results."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    snapshot.update.checked_at = _to_iso(_utc_now())
    snapshot.update.error_message = message
    save_app_state(state)
    return state


def offline_access_status(
    *,
    device_id: str,
    max_hours: int = OFFLINE_GRACE_HOURS,
    module_id: str = DEFAULT_MODULE_ID,
) -> tuple[bool, str]:
    """Determine whether cached verification is fresh enough for offline access."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    if snapshot.access_granted is not True:
        return False, "Offline access is unavailable until this device is verified online."

    if not snapshot.device_id or snapshot.device_id != device_id:
        return False, "Offline access is only available on the device last verified online."

    last_online_check = _parse_datetime(snapshot.last_online_check_at or snapshot.last_verified_at)
    if last_online_check is None:
        return False, "Offline access is unavailable because this device has not been verified online yet."

    license_expires = _parse_datetime(snapshot.license_expires_at)
    now = _utc_now()
    if license_expires is not None and license_expires <= now:
        return False, (
            "Your cached license has expired. Please connect to the internet and renew your license "
            f"to continue using {get_module(_normalize_module_id(module_id)).name}.\nSupport: {SUPPORT_EMAIL}"
        )

    age = now - last_online_check
    if age > timedelta(hours=max_hours):
        return False, "Offline access expired after 7 days. Connect to the server to continue."

    return True, (
        "Using cached license verification. "
        f"Last server check was on {last_online_check.astimezone().strftime('%Y-%m-%d %H:%M')}."
    )


def parse_state_datetime(value: str | None) -> datetime | None:
    """Expose the local timestamp parser to startup/runtime helpers."""
    return _parse_datetime(value)


def mark_five_day_warning_shown(module_id: str = DEFAULT_MODULE_ID) -> LocalAppState:
    """Persist that today's startup expiry warning has been shown."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    snapshot.last_five_day_warning_at = _to_iso(_utc_now())
    save_app_state(state)
    return state


def mark_final_warning_shown(module_id: str = DEFAULT_MODULE_ID) -> LocalAppState:
    """Persist that the final 1-minute warning has been shown."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    snapshot.final_warning_shown_at = _to_iso(_utc_now())
    snapshot.final_warning_pending = False
    save_app_state(state)
    return state


def set_final_warning_pending(
    pending: bool,
    module_id: str = DEFAULT_MODULE_ID,
) -> LocalAppState:
    """Persist whether the final expiry warning still needs to be shown."""
    state = load_app_state()
    snapshot = _ensure_application_state(state, module_id)
    snapshot.final_warning_pending = pending
    save_app_state(state)
    return state


def mandatory_update_message(module_id: str = DEFAULT_MODULE_ID) -> str | None:
    """Return the mandatory-update block message, if one is cached."""
    normalized_module_id = _normalize_module_id(module_id)
    snapshot = load_application_state(normalized_module_id)
    if not snapshot.update.update_available or not snapshot.update.is_mandatory:
        return None

    module = get_module(normalized_module_id)
    latest = snapshot.update.latest_version or "unknown"
    current = snapshot.update.current_version or "unknown"
    details = [
        f"A mandatory {module.name} update is available.",
        f"Current version: {current}",
        f"Latest version: {latest}",
        "",
        f"Install the latest {module.name} release from your licensed release channel.",
        f"Support: {SUPPORT_EMAIL}",
    ]
    if snapshot.update.release_notes:
        details.append("")
        details.append("Release notes:")
        details.append(snapshot.update.release_notes)
    return "\n".join(details)
