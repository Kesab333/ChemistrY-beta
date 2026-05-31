"""Standalone desktop entry point for ChemistrY Simulation Software."""

from __future__ import annotations

import logging
import logging.handlers
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from logging.handlers import RotatingFileHandler

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QColor, QIcon, QPalette
from PyQt6.QtWidgets import QApplication, QMessageBox, QWidget

from core.application_context import get_active_module, set_active_module
from core.app_state import (
    clear_auth_state,
    load_app_state,
    load_application_state,
    mandatory_update_message,
    mark_final_warning_shown,
    mark_five_day_warning_shown,
    offline_access_status,
    parse_state_datetime,
    record_license_failure,
    record_license_success,
    record_update_error,
    record_update_result,
    set_active_application,
    set_final_warning_pending,
)
from core.app_storage import get_app_storage_file
from core.design_system import DS
from core.runtime_session import (
    enable_safe_mode,
    get_runtime_session,
    mark_startup_time,
)
from core.startup_guard import abort_startup, begin_startup, complete_startup
from core.theme_manager import ThemeManager
from desktop import (
    APIResponseError,
    AuthClient,
    DEFAULT_APP_VERSION,
    HeartbeatMonitor,
    InvalidCredentialsError,
    LicenseClient,
    RequestTimeoutError,
    ServerUnavailableError,
    UpdateClient,
    generate_device_id,
    is_account_switch_block,
)
from modules.app_registry import ApplicationModule
from ui.login_window import LoginWindow
from ui.main_window import MainWindow


CLIENT_APP_VERSION = DEFAULT_APP_VERSION
SUPPORT_EMAIL = "chemistry.support@gmail.com"
FIVE_DAY_WARNING_WINDOW = timedelta(days=5)
FINAL_WARNING_WINDOW = timedelta(minutes=1)
EXPIRY_MONITOR_INTERVAL_MS = 5000
log = logging.getLogger("ChemistrY")


@dataclass(slots=True)
class SessionContext:
    """Authenticated desktop session state used before startup checks finish."""

    token: str
    device_id: str


@dataclass(slots=True)
class ModuleStartupContext:
    """Data returned after ChemistrY passes startup checks."""

    module: ApplicationModule
    token: str
    device_id: str
    update_notice: str | None = None


def _configure_logging() -> None:
    """Send desktop integration logs to both console and AppData."""
    log_file = get_app_storage_file("desktop.log")
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    try:
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        handlers.append(file_handler)
    except OSError:
        pass

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        handlers=handlers,
        force=True,
    )


def _log_startup_breakdown(started_at: float) -> None:
    """Log detailed startup checkpoints for diagnostics."""
    state = get_runtime_session()
    checkpoints = state.startup_checkpoints
    first_paint = checkpoints.get("first_paint")
    ui_ready = checkpoints.get("ui_ready")
    access_ready = checkpoints.get("access_ready")
    app_created = checkpoints.get("app_created")
    window_created = checkpoints.get("window_created")
    renderer_init = checkpoints.get("renderer_init")

    if ui_ready is not None and app_created is not None:
        log.info(
            "Startup timing: ui_init=%.1f ms",
            (ui_ready - app_created) * 1000.0,
        )
    if access_ready is not None and app_created is not None:
        log.info(
            "Startup timing: access_checks=%.1f ms",
            (access_ready - app_created) * 1000.0,
        )
    if renderer_init is not None and window_created is not None:
        log.info(
            "Startup timing: renderer_init=%.1f ms",
            (renderer_init - window_created) * 1000.0,
        )
    if first_paint is not None:
        log.info(
            "Startup timing: first_paint_timestamp=%.1f ms",
            (first_paint - started_at) * 1000.0,
        )
    log.info(
        "Startup timing: total=%.1f ms",
        (time.perf_counter() - started_at) * 1000.0,
    )


def _apply_palette(app: QApplication) -> None:
    """Apply a palette that follows the current design-system colours."""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(DS.BG_BASE))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(DS.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Base, QColor(DS.BG_SURFACE))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(DS.BG_ELEVATED))
    palette.setColor(QPalette.ColorRole.Text, QColor(DS.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Button, QColor(DS.BG_ELEVATED))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(DS.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(DS.ACCENT_DIM))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(DS.ACCENT))
    palette.setColor(QPalette.ColorRole.Link, QColor(DS.ACCENT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(DS.AMBER))
    app.setPalette(palette)
    app.setStyleSheet(DS.stylesheet())


def _configure_application(app: QApplication, module: ApplicationModule | None = None) -> None:
    """Apply global application settings for the current module branding."""
    active_module = module or get_active_module()
    app.setApplicationName(active_module.name)
    app.setApplicationDisplayName(active_module.display_name)
    app.setApplicationVersion(active_module.version or CLIENT_APP_VERSION)
    app.setOrganizationName("NIT Karnataka - ChemistrY Simulation Software")

    icon_path = active_module.resolve_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    state = load_app_state()
    ThemeManager.bind_application(app)
    ThemeManager.set_theme(state.theme_preference or "light")
    _apply_palette(app)


def _prompt_for_login(message: str | None = None) -> str | None:
    """Show the login window and return a freshly stored token."""
    active_module = get_active_module()
    dialog = LoginWindow(
        title=f"{active_module.name} Access Portal",
        message=message
        or "Sign in to verify your license, bind this device, and continue.",
    )
    if dialog.exec() != LoginWindow.DialogCode.Accepted:
        return None
    return dialog.access_token or AuthClient().load_token()


def _ensure_token(auth_client: AuthClient) -> str | None:
    """Load a token if it exists, otherwise collect one through the login window."""
    token = auth_client.load_token()
    if token:
        return token

    token = _prompt_for_login()
    if token:
        auth_client.token = token
    return token


def _bootstrap_session() -> SessionContext | None:
    """Collect an authenticated session before the desktop app starts."""
    auth_client = AuthClient()
    token = _ensure_token(auth_client)
    if not token:
        return None
    return SessionContext(token=token, device_id=generate_device_id())


def _license_block_message(module: ApplicationModule, status: str, backend_message: str) -> str:
    """Build the user-facing block message for inactive licenses."""
    if status == "expired":
        return (
            "Your license has expired.\n\n"
            f"Please connect to the internet and renew your license to continue using {module.name}.\n"
            f"Support: {SUPPORT_EMAIL}"
        )
    if status == "revoked":
        return backend_message or f"Your license has been revoked. Please contact support.\nSupport: {SUPPORT_EMAIL}"
    return backend_message or f"Your license is not active.\nSupport: {SUPPORT_EMAIL}"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _same_local_day(left: str | None, right: datetime) -> bool:
    parsed = parse_state_datetime(left)
    if parsed is None:
        return False
    return parsed.astimezone().date() == right.astimezone().date()


def _device_change_warning_message(remaining_changes: int) -> str:
    """Build the user-facing warning for low device-switch headroom."""
    if remaining_changes <= 0:
        return (
            "Device change limit reached.\n\n"
            "This computer remains authorized, but you cannot switch to another device without contacting support.\n"
            f"Support: {SUPPORT_EMAIL}"
        )
    return (
        "Warning:\n"
        f"You have only {remaining_changes} device change"
        f"{'' if remaining_changes == 1 else 's'} remaining.\n\n"
        "Please avoid unnecessary device switches.\n"
        f"Support: {SUPPORT_EMAIL}"
    )


def _expiry_warning_message(module: ApplicationModule, expiry: datetime, *, final_warning: bool) -> str:
    """Return the five-day or final-minute expiry warning text."""
    if final_warning:
        return (
            "Your license will expire in 1 minute.\n\n"
            "Please renew to continue.\n"
            f"Support: {SUPPORT_EMAIL}"
        )

    remaining = expiry - _utc_now()
    remaining_days = max(1, int((remaining.total_seconds() + 86399) // 86400))
    return (
        f"Your license will expire in {remaining_days} day"
        f"{'' if remaining_days == 1 else 's'}.\n\n"
        f"Please renew to continue using {module.name}.\n"
        f"Support: {SUPPORT_EMAIL}"
    )


def _show_startup_license_warnings(module: ApplicationModule, parent: QWidget | None = None) -> None:
    """Show startup-only expiry warnings based on the cached active license."""
    state = load_application_state(module.id)
    expiry = parse_state_datetime(state.license_expires_at)
    if expiry is None:
        set_final_warning_pending(False, module.id)
        return

    now = _utc_now()
    if expiry <= now:
        set_final_warning_pending(False, module.id)
        return

    remaining = expiry - now
    if remaining <= FINAL_WARNING_WINDOW:
        if state.final_warning_pending or not state.final_warning_shown_at:
            QMessageBox.warning(
                parent,
                "License Expiry Warning",
                _expiry_warning_message(module, expiry, final_warning=True),
            )
            mark_final_warning_shown(module.id)
        return

    set_final_warning_pending(True, module.id)
    if remaining <= FIVE_DAY_WARNING_WINDOW and not _same_local_day(state.last_five_day_warning_at, now):
        QMessageBox.warning(
            parent,
            "License Expiry Warning",
            _expiry_warning_message(module, expiry, final_warning=False),
        )
        mark_five_day_warning_shown(module.id)


def _format_update_message(module: ApplicationModule, result) -> str:
    """Create a readable startup message for update availability."""
    lines = [
        "A new version is available.",
        f"Current version: {result.current_version}",
        f"Latest version: {result.latest_version}",
        "",
        f"Download the latest installer from your licensed {module.name} release channel.",
    ]
    if result.release_notes:
        lines.extend(["", "Release notes:", result.release_notes])
    return "\n".join(lines)


def _run_module_update_check(module: ApplicationModule) -> tuple[bool, str | None]:
    """Check for updates and return whether activation may continue."""
    try:
        result = UpdateClient().check_for_updates(
            module.version or CLIENT_APP_VERSION,
            product_code=module.license_product_code,
        )
    except (ServerUnavailableError, RequestTimeoutError, APIResponseError) as exc:
        log.warning("%s startup update check failed: %s", module.name, exc)
        record_update_error(str(exc), module_id=module.id)
        cached_block = mandatory_update_message(module.id)
        if cached_block:
            return False, cached_block
        return True, None

    record_update_result(
        current_version=result.current_version,
        latest_version=result.latest_version,
        update_available=result.update_available,
        is_mandatory=result.is_mandatory,
        download_url=result.download_url,
        release_notes=result.release_notes,
        module_id=module.id,
    )

    if not result.update_available:
        return True, None

    update_message = _format_update_message(module, result)
    if result.is_mandatory:
        return False, update_message
    return True, update_message


def _run_module_access_checks(
    session_context: SessionContext,
    module: ApplicationModule,
    *,
    parent: QWidget | None = None,
) -> ModuleStartupContext | None:
    """Run module-specific license, update, and offline checks."""
    auth_client = AuthClient()
    auth_client.token = session_context.token
    license_client = LicenseClient()
    device_id = session_context.device_id

    while True:
        token = _ensure_token(auth_client)
        if not token:
            return None

        try:
            current_user = auth_client.get_current_user()
            user_email = current_user.get("email") if isinstance(current_user, dict) else None

            status_result = license_client.get_license_status(
                token,
                product_code=module.license_product_code,
            )
            if status_result.status != "active":
                block_message = _license_block_message(
                    module,
                    status_result.status,
                    status_result.message,
                )
                record_license_failure(
                    user_email=user_email,
                    device_id=device_id,
                    license_expires_at=status_result.expiry_date,
                    license_status=status_result.status,
                    license_type=status_result.license_type,
                    days_remaining=status_result.days_remaining,
                    current_device_name=status_result.current_device_name,
                    device_changes_used=status_result.device_changes_used,
                    max_device_changes=status_result.max_device_changes,
                    remaining_device_changes=status_result.remaining_device_changes,
                    message=block_message,
                    module_id=module.id,
                )
                auth_client.clear_token()
                clear_auth_state(module_id=module.id)
                QMessageBox.critical(parent, "License Required", block_message)
                return None

            verification = license_client.verify_license(
                token,
                device_id,
                app_version=module.version or CLIENT_APP_VERSION,
                product_code=module.license_product_code,
            )
        except InvalidCredentialsError as exc:
            auth_client.clear_token()
            clear_auth_state(module_id=module.id)
            token = _prompt_for_login(f"{exc}\n\nPlease sign in again to continue.")
            if not token:
                return None
            auth_client.token = token
            session_context.token = token
            continue
        except (ServerUnavailableError, RequestTimeoutError) as exc:
            allowed, offline_message = offline_access_status(
                device_id=device_id,
                module_id=module.id,
            )
            if allowed:
                log.warning("Starting %s in offline mode: %s", module.name, offline_message)
                allow_updates, update_notice = _run_module_update_check(module)
                if not allow_updates and update_notice:
                    QMessageBox.critical(parent, "Update Required", update_notice)
                    return None
                _show_startup_license_warnings(module, parent)
                session_context.token = token
                return ModuleStartupContext(
                    module=module,
                    token=token,
                    device_id=device_id,
                    update_notice=update_notice,
                )

            QMessageBox.critical(
                parent,
                "Server Unreachable",
                f"{exc}\n\n{offline_message}",
            )
            return None
        except APIResponseError as exc:
            QMessageBox.critical(parent, "License Verification Error", str(exc))
            return None

        if not verification.access_granted:
            if (
                (verification.status or status_result.status) == "active"
                and is_account_switch_block(verification.message)
            ):
                log.warning(
                    "Ignoring account-bound device verification denial for device %s",
                    device_id[:12],
                )
                verification.access_granted = True
                verification.message = "License validated successfully."

        if not verification.access_granted:
            record_license_failure(
                user_email=user_email,
                device_id=device_id,
                license_expires_at=verification.expiry_date or status_result.expiry_date,
                license_status=verification.status or status_result.status,
                license_type=verification.license_type or status_result.license_type,
                days_remaining=verification.days_remaining or status_result.days_remaining,
                current_device_name=verification.current_device_name or status_result.current_device_name,
                device_changes_used=verification.device_changes_used,
                max_device_changes=verification.max_device_changes,
                remaining_device_changes=verification.remaining_device_changes,
                message=verification.message,
                module_id=module.id,
            )
            if (verification.status or status_result.status) in {"expired", "revoked"}:
                auth_client.clear_token()
                clear_auth_state(module_id=module.id)
            QMessageBox.critical(parent, "Access Denied", verification.message)
            return None

        record_license_success(
            user_email=user_email,
            device_id=device_id,
            license_expires_at=verification.expiry_date or status_result.expiry_date,
            license_status=verification.status or status_result.status,
            license_type=verification.license_type or status_result.license_type,
            days_remaining=verification.days_remaining or status_result.days_remaining,
            current_device_name=verification.current_device_name or status_result.current_device_name,
            device_changes_used=verification.device_changes_used,
            max_device_changes=verification.max_device_changes,
            remaining_device_changes=verification.remaining_device_changes,
            message=verification.message or status_result.message,
            module_id=module.id,
        )
        log.info("%s license validated for %s on device %s", module.name, user_email, device_id[:12])
        if verification.remaining_device_changes is not None and verification.remaining_device_changes <= 2:
            QMessageBox.warning(
                parent,
                "Device Usage Warning",
                _device_change_warning_message(verification.remaining_device_changes),
            )
        session_context.token = token
        break

    allow_updates, update_notice = _run_module_update_check(module)
    if not allow_updates and update_notice:
        QMessageBox.critical(parent, "Update Required", update_notice)
        return None
    _show_startup_license_warnings(module, parent)
    return ModuleStartupContext(
        module=module,
        token=session_context.token,
        device_id=device_id,
        update_notice=update_notice,
    )


def _start_heartbeat_monitor(
    app: QApplication,
    token: str,
    device_id: str,
    module: ApplicationModule,
) -> HeartbeatMonitor:
    """Start the background heartbeat monitor for the current session."""
    monitor = HeartbeatMonitor(
        token,
        device_id,
        module.version or CLIENT_APP_VERSION,
        product_code=module.license_product_code,
        module_id=module.id,
        parent=app,
    )
    monitor.status_message.connect(lambda message: log.info("%s heartbeat: %s", module.name, message))
    monitor.start()
    return monitor


def _start_expiry_monitor(app: QApplication, window: MainWindow, module: ApplicationModule) -> QTimer:
    """Watch the cached expiry timestamp while the desktop app is running."""
    timer = QTimer(window)
    timer.setInterval(EXPIRY_MONITOR_INTERVAL_MS)

    def _tick() -> None:
        state = load_application_state(module.id)
        expiry = parse_state_datetime(state.license_expires_at)
        if expiry is None:
            set_final_warning_pending(False, module.id)
            return

        now = _utc_now()
        remaining = expiry - now
        if remaining <= timedelta(0):
            set_final_warning_pending(False, module.id)
            AuthClient().clear_token()
            clear_auth_state(module_id=module.id)
            QMessageBox.critical(
                window,
                "License Expired",
                _license_block_message(module, "expired", ""),
            )
            timer.stop()
            app.quit()
            return

        if remaining <= FINAL_WARNING_WINDOW and (state.final_warning_pending or not state.final_warning_shown_at):
            QMessageBox.warning(
                window,
                "License Expiry Warning",
                _expiry_warning_message(module, expiry, final_warning=True),
            )
            mark_final_warning_shown(module.id)
            return

        if remaining > FINAL_WARNING_WINDOW and not state.final_warning_pending:
            set_final_warning_pending(True, module.id)

    timer.timeout.connect(_tick)
    timer.start()
    _tick()
    return timer


def main() -> int:
    """Start ChemistrY Simulation Software if a session can be established."""
    startup_started_at = time.perf_counter()
    session_state = get_runtime_session()
    session_state.startup_started_at = startup_started_at
    mark_startup_time("process_start", startup_started_at)
    _configure_logging()
    startup_guard = begin_startup(_utc_now().isoformat())
    if startup_guard.safe_mode_pending:
        enable_safe_mode()
        log.warning(
            "Startup guard activated Safe Mode after %d failed launch(es).",
            startup_guard.consecutive_startup_failures,
        )

    persisted_state = load_app_state()
    module = set_active_module(persisted_state.active_application or get_active_module().id)
    set_active_application(module.id)

    app = QApplication(sys.argv)
    mark_startup_time("app_created")
    _configure_application(app, module)

    session_context = _bootstrap_session()
    if session_context is None:
        abort_startup()
        log.warning("Startup blocked because authentication was cancelled.")
        return 1

    startup_context = _run_module_access_checks(session_context, module)
    if startup_context is None:
        abort_startup()
        return 1

    mark_startup_time("access_ready")
    set_active_application(startup_context.module.id)
    _configure_application(app, startup_context.module)
    window = MainWindow()
    mark_startup_time("window_created")
    window.begin_first_paint_tracking(startup_started_at)

    startup_completion_scheduled = {"done": False}

    def _complete_startup_after_stable_paint() -> None:
        if startup_completion_scheduled["done"]:
            return
        startup_completion_scheduled["done"] = True
        complete_startup(_utc_now().isoformat())
        _log_startup_breakdown(startup_started_at)

    def _on_first_paint(_elapsed_ms: float) -> None:
        mark_startup_time("first_paint")
        QTimer.singleShot(800, _complete_startup_after_stable_paint)

    window.first_paint_completed.connect(_on_first_paint)

    def _handle_access_lost(message: str) -> None:
        active_module = get_active_module()
        AuthClient().clear_token()
        clear_auth_state(module_id=active_module.id)
        QMessageBox.critical(window, "License Access Lost", message)
        app.quit()

    heartbeat_monitor = _start_heartbeat_monitor(
        app,
        startup_context.token,
        startup_context.device_id,
        startup_context.module,
    )
    expiry_monitor = _start_expiry_monitor(app, window, startup_context.module)

    heartbeat_monitor.access_lost.connect(_handle_access_lost)
    app.aboutToQuit.connect(heartbeat_monitor.stop)
    app.aboutToQuit.connect(window.shutdown)
    app.aboutToQuit.connect(logging.shutdown)
    app.setProperty("platform_heartbeat_monitor", heartbeat_monitor)
    app.setProperty("platform_expiry_monitor", expiry_monitor)

    window.show()
    mark_startup_time("ui_ready")

    if session_state.safe_mode.enabled:
        QMessageBox.warning(window, "Safe Mode", "Application started in Safe Mode.")

    log.info(
        "Renderer mode: %s%s",
        session_state.renderer_lock.renderer_mode,
        " (Safe Mode)" if session_state.safe_mode.enabled else "",
    )

    if startup_context.update_notice:
        QMessageBox.information(
            window,
            f"{startup_context.module.name} Update",
            startup_context.update_notice,
        )

    log.info("%s started - entering event loop.", startup_context.module.display_name)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
