"""Compatibility wrapper for desktop licensing, device, and update services."""

from desktop.device_client import generate_device_id, get_device_name
from desktop.license_client import LicenseClient, LicenseStatusResult, LicenseVerificationResult
from desktop.update_client import DEFAULT_APP_VERSION, UpdateCheckResult, UpdateClient, check_for_updates


def verify_license(
    token: str,
    device_id: str,
    *,
    app_version: str = DEFAULT_APP_VERSION,
    product_code: str | None = None,
) -> LicenseVerificationResult:
    """Compatibility helper used by existing startup code."""
    return LicenseClient().verify_license(
        token,
        device_id,
        app_version=app_version,
        device_name=get_device_name(),
        product_code=product_code,
    )


__all__ = [
    "DEFAULT_APP_VERSION",
    "LicenseClient",
    "LicenseStatusResult",
    "LicenseVerificationResult",
    "UpdateCheckResult",
    "UpdateClient",
    "check_for_updates",
    "generate_device_id",
    "get_device_name",
    "verify_license",
]
