"""License validation and device binding client for ChemistrY desktop."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from .auth_client import APIClient, APIResponseError, InvalidCredentialsError
from .device_client import get_device_name


log = logging.getLogger("ChemistrY.desktop.license")
_ACCOUNT_SWITCH_BLOCK_MARKERS = (
    "device is already registered to another account",
    "device is already registered under another account",
    "device is registered to another account",
    "device belongs to another account",
    "device is linked to another account",
    "device is already linked to another account",
)


def is_account_switch_block(message: str | None) -> bool:
    """Return whether the backend message is enforcing account-bound device ownership."""
    if not message:
        return False
    normalized = " ".join(str(message).lower().split())
    if any(marker in normalized for marker in _ACCOUNT_SWITCH_BLOCK_MARKERS):
        return True
    return "device" in normalized and (
        "another account" in normalized or "different account" in normalized
    )


@dataclass(slots=True)
class LicenseStatusResult:
    """Current license state returned by GET /license-status."""

    success: bool
    message: str
    status: str
    license_type: str
    expiry_date: str | None = None
    days_remaining: int | None = None
    trial_start: str | None = None
    trial_end: str | None = None
    device_changes_used: int | None = None
    max_device_changes: int | None = None
    remaining_device_changes: int | None = None
    current_device_name: str | None = None

    @property
    def is_active(self) -> bool:
        return self.status == "active"


@dataclass(slots=True)
class LicenseVerificationResult:
    """Device binding / access result returned by POST /verify-license."""

    access_granted: bool
    message: str
    device_registered: bool
    registered_devices: int
    max_devices: int
    expiry_date: str | None = None
    status: str | None = None
    license_type: str | None = None
    days_remaining: int | None = None
    device_changes_used: int | None = None
    max_device_changes: int | None = None
    remaining_device_changes: int | None = None
    current_device_name: str | None = None


class LicenseClient(APIClient):
    """Client for license status checks and device binding."""

    def get_license_status(
        self,
        token: str,
        *,
        product_code: str | None = None,
    ) -> LicenseStatusResult:
        """Fetch the current license status for the authenticated user."""
        params = {"product_code": product_code} if product_code else None
        response = self.request("GET", "/license-status", token=token, params=params)
        if response.status_code == 401:
            raise InvalidCredentialsError("Your session has expired. Please sign in again.")
        if response.status_code >= 400:
            raise APIResponseError(f"License status check failed: {response.text}")

        data = self.parse_json(response)
        result = LicenseStatusResult(
            success=bool(data.get("success", True)),
            message=str(data.get("message", "")),
            status=str(data.get("status", "unknown")),
            license_type=str(data.get("license_type", "unknown")),
            expiry_date=data.get("expiry_date"),
            days_remaining=data.get("days_remaining", data.get("remaining_days")),
            trial_start=data.get("trial_start"),
            trial_end=data.get("trial_end"),
            device_changes_used=data.get("device_changes_used"),
            max_device_changes=data.get("max_device_changes"),
            remaining_device_changes=data.get("remaining_device_changes"),
            current_device_name=data.get("current_device_name"),
        )
        log.info("License status %s (%s)", result.status, result.license_type)
        return result

    def verify_license(
        self,
        token: str,
        device_id: str,
        *,
        app_version: str,
        device_name: str | None = None,
        product_code: str | None = None,
    ) -> LicenseVerificationResult:
        """Bind/validate this device using POST /verify-license."""
        payload = {
            "device_id": device_id,
            "device_name": device_name or get_device_name(),
            "app_version": app_version,
        }
        if product_code:
            payload["product_code"] = product_code
        response = self.request(
            "POST",
            "/verify-license",
            token=token,
            headers={"Content-Type": "application/json"},
            json=payload,
        )
        if response.status_code == 401:
            raise InvalidCredentialsError("Your session has expired. Please sign in again.")
        if response.status_code >= 400:
            raise APIResponseError(response.text)

        data = self.parse_json(response)
        result = LicenseVerificationResult(
            access_granted=bool(data.get("access_granted", False)),
            message=str(data.get("message", "")),
            device_registered=bool(data.get("device_registered", False)),
            registered_devices=int(data.get("registered_devices", 0)),
            max_devices=int(data.get("max_devices", 1)),
            expiry_date=data.get("expiry_date") or data.get("license_expires_at"),
            status=data.get("status"),
            license_type=data.get("license_type"),
            days_remaining=data.get("days_remaining", data.get("remaining_days")),
            device_changes_used=data.get("device_changes_used"),
            max_device_changes=data.get("max_device_changes"),
            remaining_device_changes=data.get("remaining_device_changes"),
            current_device_name=data.get("current_device_name"),
        )
        log.info(
            "License verification access_granted=%s status=%s device_registered=%s",
            result.access_granted,
            result.status,
            result.device_registered,
        )
        return result

