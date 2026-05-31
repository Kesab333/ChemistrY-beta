"""Heartbeat service for keeping desktop access state in sync."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from PyQt6.QtCore import QObject, QThread, QTimer, pyqtSignal

from core.app_state import (
    offline_access_status,
    record_license_failure,
    record_heartbeat_success,
)
from modules.app_registry import DEFAULT_MODULE_ID
from .auth_client import APIClient, APIResponseError, InvalidCredentialsError
from .device_client import get_device_name
from .license_client import is_account_switch_block


HEARTBEAT_INTERVAL_HOURS = 24
HEARTBEAT_POLL_INTERVAL_MS = 60 * 60 * 1000
log = logging.getLogger("ChemistrY.desktop.heartbeat")


@dataclass(slots=True)
class HeartbeatResult:
    """Heartbeat result returned by POST /heartbeat."""

    success: bool
    message: str
    status: str
    license_type: str
    expiry_date: str | None = None
    days_remaining: int | None = None
    device_registered: bool = False

    @property
    def access_granted(self) -> bool:
        if self.status == "active" and is_account_switch_block(self.message):
            return True
        return self.success and self.status == "active"


class HeartbeatClient(APIClient):
    """Client for the /heartbeat endpoint."""

    def send_heartbeat(
        self,
        token: str,
        device_id: str,
        *,
        app_version: str,
        device_name: str | None = None,
        product_code: str | None = None,
    ) -> HeartbeatResult:
        """Send a heartbeat to validate the current device and license."""
        payload = {
            "device_id": device_id,
            "device_name": device_name or get_device_name(),
            "app_version": app_version,
        }
        if product_code:
            payload["product_code"] = product_code
        response = self.request(
            "POST",
            "/heartbeat",
            token=token,
            headers={"Content-Type": "application/json"},
            json=payload,
        )
        if response.status_code == 401:
            raise InvalidCredentialsError("Your session has expired. Please sign in again.")
        if response.status_code >= 400:
            raise APIResponseError(response.text)

        data = self.parse_json(response)
        result = HeartbeatResult(
            success=bool(data.get("success", False)),
            message=str(data.get("message", "")),
            status=str(data.get("status", "unknown")),
            license_type=str(data.get("license_type", "unknown")),
            expiry_date=data.get("expiry_date"),
            days_remaining=data.get("days_remaining", data.get("remaining_days")),
            device_registered=bool(data.get("device_registered", False)),
        )
        log.info("Heartbeat success=%s status=%s", result.success, result.status)
        return result


class _HeartbeatWorker(QThread):
    """Run the heartbeat request off the UI thread."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(
        self,
        token: str,
        device_id: str,
        app_version: str,
        *,
        product_code: str | None = None,
    ) -> None:
        super().__init__()
        self._token = token
        self._device_id = device_id
        self._app_version = app_version
        self._product_code = product_code

    def run(self) -> None:
        try:
            result = HeartbeatClient().send_heartbeat(
                self._token,
                self._device_id,
                app_version=self._app_version,
                product_code=self._product_code,
            )
        except Exception as exc:  # noqa: BLE001 - forwarded to UI-safe signal
            self.failed.emit(str(exc))
            return
        self.succeeded.emit(result)


class HeartbeatMonitor(QObject):
    """Periodic heartbeat monitor that enforces the 7-day offline grace window."""

    access_lost = pyqtSignal(str)
    status_message = pyqtSignal(str)

    def __init__(
        self,
        token: str,
        device_id: str,
        app_version: str,
        *,
        product_code: str | None = None,
        module_id: str = DEFAULT_MODULE_ID,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._token = token
        self._device_id = device_id
        self._app_version = app_version
        self._product_code = product_code
        self._module_id = module_id
        self._worker: _HeartbeatWorker | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(HEARTBEAT_POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        """Start periodic heartbeat checks."""
        self._timer.start()

    def stop(self) -> None:
        """Stop the timer and any in-flight worker."""
        self._timer.stop()
        if self._worker and self._worker.isRunning():
            self._worker.wait(3000)
        if self._worker:
            self._worker.deleteLater()
            self._worker = None

    def _tick(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self._worker = _HeartbeatWorker(
            self._token,
            self._device_id,
            self._app_version,
            product_code=self._product_code,
        )
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.finished.connect(self._cleanup_worker)
        self._worker.start()

    def _on_success(self, result: HeartbeatResult) -> None:
        message = result.message
        if is_account_switch_block(message):
            log.warning(
                "Ignoring account-bound device heartbeat denial for device %s",
                self._device_id[:12],
            )
            message = "License validation successful."

        if not result.access_granted:
            record_license_failure(
                user_email=None,
                device_id=self._device_id,
                license_expires_at=result.expiry_date,
                license_status=result.status,
                license_type=result.license_type,
                days_remaining=result.days_remaining,
                message=message or "Your license is no longer active.",
                module_id=self._module_id,
            )
            self.access_lost.emit(message or "Your license is no longer active.")
            return

        record_heartbeat_success(
            device_id=self._device_id,
            license_expires_at=result.expiry_date,
            license_status=result.status,
            license_type=result.license_type,
            days_remaining=result.days_remaining,
            message=message,
            module_id=self._module_id,
        )
        self.status_message.emit(message or "Heartbeat successful.")

    def _on_failure(self, message: str) -> None:
        allowed, offline_message = offline_access_status(
            device_id=self._device_id,
            module_id=self._module_id,
        )
        if allowed:
            warning_message = message or offline_message
            log.warning("Heartbeat failed but offline grace remains valid: %s", warning_message)
            self.status_message.emit(warning_message)
            return
        self.access_lost.emit(message or offline_message)

    def _cleanup_worker(self) -> None:
        if self._worker is None:
            return
        self._worker.deleteLater()
        self._worker = None

