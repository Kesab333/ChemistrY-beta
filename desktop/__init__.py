"""Transportable desktop service layer for ChemistrY licensing integration."""

from .auth_client import (
    APIClient,
    APIResponseError,
    AuthClient,
    AuthClientError,
    InvalidCredentialsError,
    LoginResult,
    RequestTimeoutError,
    ServerUnavailableError,
)
from .device_client import generate_device_id, get_device_name
from .license_client import (
    LicenseClient,
    LicenseStatusResult,
    LicenseVerificationResult,
    is_account_switch_block,
)
from .update_client import DEFAULT_APP_VERSION, UpdateCheckResult, UpdateClient

__all__ = [
    "APIClient",
    "APIResponseError",
    "AuthClient",
    "AuthClientError",
    "InvalidCredentialsError",
    "LicenseClient",
    "LicenseStatusResult",
    "LicenseVerificationResult",
    "LoginResult",
    "RequestTimeoutError",
    "ServerUnavailableError",
    "UpdateCheckResult",
    "UpdateClient",
    "DEFAULT_APP_VERSION",
    "generate_device_id",
    "get_device_name",
    "is_account_switch_block",
]

try:
    from .heartbeat_client import HeartbeatClient, HeartbeatMonitor, HeartbeatResult
except ModuleNotFoundError:  # pragma: no cover - optional when PyQt6 is unavailable
    pass
else:
    __all__.extend(["HeartbeatClient", "HeartbeatMonitor", "HeartbeatResult"])

