"""Desktop update-check client for ChemistrY."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from .auth_client import APIClient, APIResponseError


DEFAULT_APP_VERSION = "1.0.0"
log = logging.getLogger("ChemistrY.desktop.update")


@dataclass(slots=True)
class UpdateCheckResult:
    """Update metadata returned by GET /check-version."""

    current_version: str
    latest_version: str
    update_available: bool
    is_mandatory: bool
    mandatory: bool
    download_url: str
    release_notes: str
    file_hash: str | None = None
    file_size: int | None = None
    minimum_os: str = "Windows 10"


class UpdateClient(APIClient):
    """Client for update/version checks."""

    def check_for_updates(
        self,
        current_version: str,
        *,
        product_code: str | None = None,
    ) -> UpdateCheckResult:
        """Check the backend for a newer ChemistrY release."""
        params = {"current_version": current_version}
        if product_code:
            params["product_code"] = product_code
        response = self.request(
            "GET",
            "/check-version",
            params=params,
        )
        if response.status_code >= 400:
            raise APIResponseError(f"Update check failed: {response.text}")

        data = self.parse_json(response)
        result = UpdateCheckResult(
            current_version=str(data.get("current_version") or current_version),
            latest_version=str(data["latest_version"]),
            update_available=bool(data.get("update_available", False)),
            is_mandatory=bool(data.get("is_mandatory", data.get("mandatory", False))),
            mandatory=bool(data.get("mandatory", data.get("is_mandatory", False))),
            download_url=str(data.get("download_url", "")),
            release_notes=str(data.get("release_notes", "")),
            file_hash=data.get("file_hash"),
            file_size=int(data["file_size"]) if data.get("file_size") is not None else None,
            minimum_os=str(data.get("minimum_os", "Windows 10")),
        )
        log.info(
            "Update check current=%s latest=%s available=%s mandatory=%s",
            result.current_version,
            result.latest_version,
            result.update_available,
            result.is_mandatory,
        )
        return result


def check_for_updates(
    current_version: str,
    *,
    product_code: str | None = None,
) -> UpdateCheckResult:
    """Compatibility helper for existing callers."""
    return UpdateClient().check_for_updates(
        current_version=current_version,
        product_code=product_code,
    )

