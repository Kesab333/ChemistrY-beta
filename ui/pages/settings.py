"""
Application preferences and account controls.
"""

from __future__ import annotations

import sys

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from core.application_context import get_active_module
from core.app_state import (
    get_application_state,
    load_app_state,
    mandatory_update_message,
    record_update_error,
    record_update_result,
    update_theme_preference,
)
from core.auth_client import AuthClient
from core.licensing_client import DEFAULT_APP_VERSION, check_for_updates
from core.simulation_registry import SimulationRegistry
from ui.pages.base import BasePage
from core.design_system import DS
from ui.widgets import SeparatorLine, ThemeToggleButton


class UpdateCheckWorker(QThread):
    """Run the update check without freezing the settings page."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, current_version: str, *, product_code: str | None = None) -> None:
        super().__init__()
        self._current_version = current_version
        self._product_code = product_code

    def run(self) -> None:
        try:
            result = check_for_updates(
                self._current_version,
                product_code=self._product_code,
            )
        except Exception as exc:  # noqa: BLE001 - UI-friendly bridge
            self.failed.emit(str(exc))
            return

        self.succeeded.emit(result)


class SettingsPage(BasePage):
    """Application preferences panel."""

    theme_changed = pyqtSignal(str)
    logout_requested = pyqtSignal()
    update_status_changed = pyqtSignal()

    def __init__(self, registry: SimulationRegistry, parent=None) -> None:
        super().__init__(registry, parent)
        self._cards: list[QFrame] = []
        self._update_worker: UpdateCheckWorker | None = None
        self._app_about_to_quit = self._shutdown_update_worker
        self._build_ui()
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._app_about_to_quit)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(DS.GAP_LG * 2, DS.GAP_LG, DS.GAP_LG * 2, DS.GAP_LG * 2)
        root.setSpacing(DS.GAP)

        title = QLabel("Settings")
        title.setObjectName("sectionTitle")
        root.addWidget(title)
        root.addWidget(SeparatorLine())

        appearance_card = self._make_card()
        appearance_layout = self._make_card_layout(appearance_card)
        self._cards.append(appearance_card)

        self._appearance_title = self._section_label("Appearance")
        appearance_layout.addWidget(self._appearance_title)

        theme_row = QHBoxLayout()
        theme_row.setSpacing(12)
        self._theme_label = self._muted_label("Colour Mode")
        self._theme_btn = ThemeToggleButton()
        self._theme_btn.theme_changed.connect(self._on_theme_changed)
        theme_row.addWidget(self._theme_label)
        theme_row.addWidget(self._theme_btn)
        theme_row.addStretch()
        appearance_layout.addLayout(theme_row)
        root.addWidget(appearance_card)

        account_card = self._make_card()
        account_layout = self._make_card_layout(account_card)
        self._cards.append(account_card)

        self._account_title = self._section_label("Account & Access")
        account_layout.addWidget(self._account_title)

        account_grid = QGridLayout()
        account_grid.setHorizontalSpacing(18)
        account_grid.setVerticalSpacing(10)
        self._account_labels: dict[str, QLabel] = {}
        self._account_values: dict[str, QLabel] = {}
        for row, key in enumerate(
            [
                ("Signed in as", "signed_in_as"),
                ("Session", "session"),
                ("Last verified", "last_verified"),
                ("License valid until", "valid_until"),
                ("Offline policy", "offline"),
            ]
        ):
            label = self._muted_label(key[0])
            value = self._value_label("")
            account_grid.addWidget(label, row, 0)
            account_grid.addWidget(value, row, 1)
            self._account_labels[key[1]] = label
            self._account_values[key[1]] = value
        account_layout.addLayout(account_grid)

        self._logout_btn = QPushButton("Logout")
        self._logout_btn.clicked.connect(self.logout_requested.emit)
        account_layout.addWidget(
            self._logout_btn,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        root.addWidget(account_card)

        update_card = self._make_card()
        update_layout = self._make_card_layout(update_card)
        self._cards.append(update_card)

        self._update_title = self._section_label("Updates")
        update_layout.addWidget(self._update_title)

        self._update_status = self._value_label("")
        self._update_status.setWordWrap(True)
        update_layout.addWidget(self._update_status)

        self._update_hint = self._muted_label("")
        self._update_hint.setWordWrap(True)
        update_layout.addWidget(self._update_hint)

        update_actions = QHBoxLayout()
        update_actions.setSpacing(12)
        self._update_button = QPushButton("Check for Updates")
        self._update_button.clicked.connect(self._start_update_check)
        update_actions.addWidget(self._update_button)
        update_actions.addStretch()
        update_layout.addLayout(update_actions)
        root.addWidget(update_card)

        info_card = self._make_card()
        info_layout = self._make_card_layout(info_card)
        self._cards.append(info_card)

        self._info_title = self._section_label("Application Info")
        info_layout.addWidget(self._info_title)

        info_grid = QGridLayout()
        info_grid.setHorizontalSpacing(18)
        info_grid.setVerticalSpacing(10)
        self._info_labels: list[QLabel] = []
        self._info_values: list[QLabel] = []
        rows = [
            ("Application", "ChemistrY - Physics Simulation Platform"),
            ("Version", DEFAULT_APP_VERSION),
            ("Framework", "PyQt6"),
            ("Python", sys.version.split()[0]),
            ("Platform", sys.platform),
        ]
        for row, (label_text, value_text) in enumerate(rows):
            label = self._muted_label(label_text)
            value = self._value_label(value_text)
            info_grid.addWidget(label, row, 0)
            info_grid.addWidget(value, row, 1)
            self._info_labels.append(label)
            self._info_values.append(value)
        info_layout.addLayout(info_grid)
        root.addWidget(info_card)

        root.addStretch()

    def _make_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("settingsCard")
        return card

    def _make_card_layout(self, card: QFrame) -> QVBoxLayout:
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        return layout

    def _section_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("settingsSectionLabel")
        return label

    def _muted_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("settingsMutedLabel")
        return label

    def _value_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("settingsValueLabel")
        return label

    def _apply_styles(self) -> None:
        for card in self._cards:
            card.setStyleSheet(
                f"""
                QFrame#settingsCard {{
                    background: {DS.BG_SURFACE};
                    border: 1px solid {DS.BORDER};
                    border-radius: {DS.RADIUS_LG}px;
                }}
                """
            )

        for button in (self._logout_btn, self._update_button):
            button.setStyleSheet(DS.button_style(variant="outline"))

        self.setStyleSheet(
            f"""
            QLabel#settingsSectionLabel {{
                color: {DS.ACCENT};
                font-size: 15px;
                font-weight: 700;
                background: transparent;
                border: none;
            }}
            QLabel#settingsMutedLabel {{
                color: {DS.TEXT_SECONDARY};
                font-size: 13px;
                background: transparent;
                border: none;
            }}
            QLabel#settingsValueLabel {{
                color: {DS.TEXT_PRIMARY};
                font-size: 13px;
                background: transparent;
                border: none;
            }}
            """
        )
        self._theme_btn.refresh_style()

    def _on_theme_changed(self, mode: str) -> None:
        preference = self._theme_btn.currentData()
        if isinstance(preference, str):
            update_theme_preference(preference)
        self.refresh()
        self.theme_changed.emit(mode)

    def _set_update_busy(self, busy: bool) -> None:
        self._update_button.setEnabled(not busy)
        self._update_button.setText("Checking..." if busy else "Check for Updates")

    def _start_update_check(self) -> None:
        if self._update_worker and self._update_worker.isRunning():
            return

        module = get_active_module()
        version = QApplication.instance().applicationVersion() or module.version or DEFAULT_APP_VERSION
        self._set_update_busy(True)
        self._update_hint.setText(f"Contacting the {module.update_service_name}...")
        self._update_worker = UpdateCheckWorker(
            version,
            product_code=module.license_product_code,
        )
        self._update_worker.succeeded.connect(self._on_update_check_success)
        self._update_worker.failed.connect(self._on_update_check_failure)
        self._update_worker.finished.connect(self._on_update_worker_finished)
        self._update_worker.start()

    def _on_update_check_success(self, result) -> None:
        module = get_active_module()
        record_update_result(
            current_version=result.current_version,
            latest_version=result.latest_version,
            update_available=result.update_available,
            is_mandatory=result.is_mandatory,
            download_url=result.download_url,
            release_notes=result.release_notes,
            module_id=module.id,
        )
        self.refresh()
        self.update_status_changed.emit()

    def _on_update_check_failure(self, message: str) -> None:
        record_update_error(message, module_id=get_active_module().id)
        self.refresh()

    def _on_update_worker_finished(self) -> None:
        self._set_update_busy(False)
        if self._update_worker is None:
            return
        self._update_worker.deleteLater()
        self._update_worker = None

    def _shutdown_update_worker(self) -> None:
        if self._update_worker is None:
            return
        if self._update_worker.isRunning():
            self._update_worker.wait(3000)
        if self._update_worker is not None and not self._update_worker.isRunning():
            self._update_worker.deleteLater()
            self._update_worker = None

    def refresh(self) -> None:
        module = get_active_module()
        state = load_app_state()
        module_state = get_application_state(state, module.id)
        self._apply_styles()

        signed_in_as = module_state.user_email or "Not available"
        session_text = "Saved locally" if AuthClient().load_token() else "No saved session"
        last_verified = module_state.last_verified_at or "Never"
        valid_until = module_state.license_expires_at or "Not set"
        offline_policy = "7 days after the last successful server verification"

        self._account_values["signed_in_as"].setText(signed_in_as)
        self._account_values["session"].setText(session_text)
        self._account_values["last_verified"].setText(last_verified)
        self._account_values["valid_until"].setText(valid_until)
        self._account_values["offline"].setText(offline_policy)

        if len(self._info_values) >= 2:
            self._info_values[0].setText(module.application_info_name or module.display_name)
            self._info_values[1].setText(module.version or DEFAULT_APP_VERSION)

        update = module_state.update
        if update.checked_at is None:
            self._update_status.setText("No update check has been run yet.")
            self._update_hint.setText("Use the button below to check manually.")
            self._update_status.setStyleSheet(
                f"color: {DS.TEXT_PRIMARY}; font-size: 13px; background: transparent; border: none;"
            )
        elif update.update_available:
            status = f"Update available: {update.latest_version}"
            if update.is_mandatory:
                status += " (mandatory)"
            self._update_status.setText(status)
            self._update_status.setStyleSheet(
                f"color: {DS.DANGER if update.is_mandatory else DS.ACCENT};"
                " font-size: 13px; font-weight: 600; background: transparent; border: none;"
            )
            self._update_hint.setText(
                mandatory_update_message(module.id) or "A newer version is ready to install."
            )
        else:
            current = update.current_version or module.version or DEFAULT_APP_VERSION
            self._update_status.setText(f"You're up to date on {current}.")
            self._update_status.setStyleSheet(
                f"color: {DS.TEXT_PRIMARY}; font-size: 13px; background: transparent; border: none;"
            )
            self._update_hint.setText(
                update.error_message or f"Last checked: {update.checked_at}"
            )

        if update.error_message and not update.update_available:
            self._update_hint.setText(update.error_message)

        super().refresh()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        app = QApplication.instance()
        if app is not None:
            try:
                app.aboutToQuit.disconnect(self._app_about_to_quit)
            except (TypeError, RuntimeError):
                pass
        self._shutdown_update_worker()
        super().closeEvent(event)

