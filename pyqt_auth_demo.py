"""
Small PyQt6 desktop demo for testing the ChemistrY authentication backend.

Run this file after the FastAPI server is started:
    venv\\Scripts\\python.exe pyqt_auth_demo.py
"""

from __future__ import annotations

import json
import sys
from typing import Any, Callable

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.auth_client import AuthClient, LoginResult


class ApiWorker(QThread):
    """Run blocking HTTP requests off the main UI thread."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, task: Callable[[], Any]) -> None:
        super().__init__()
        self._task = task

    def run(self) -> None:
        try:
            result = self._task()
        except Exception as exc:  # noqa: BLE001 - friendly UI demo wrapper
            self.failed.emit(str(exc))
            return

        self.succeeded.emit(result)


class AuthDemoWindow(QMainWindow):
    """Minimal UI that logs in, stores a token, and fetches /me."""

    def __init__(self) -> None:
        super().__init__()
        self.client = AuthClient()
        self._worker: ApiWorker | None = None
        self._build_ui()
        self._refresh_token_display()

    def _build_ui(self) -> None:
        self.setWindowTitle("ChemistrY Authentication Demo")
        self.resize(760, 520)

        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        intro = QLabel(
            "Use this window to test the local FastAPI authentication server."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        self.url_input = QLineEdit(self.client.base_url)
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("student@chemistry.local")

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("StrongPass123")

        form_layout.addRow("API URL", self.url_input)
        form_layout.addRow("Email", self.email_input)
        form_layout.addRow("Password", self.password_input)
        layout.addLayout(form_layout)

        button_row = QHBoxLayout()
        self.login_button = QPushButton("Login")
        self.profile_button = QPushButton("Fetch /me")
        self.logout_button = QPushButton("Clear Token")

        self.login_button.clicked.connect(self._login)
        self.profile_button.clicked.connect(self._fetch_profile)
        self.logout_button.clicked.connect(self._clear_token)

        button_row.addWidget(self.login_button)
        button_row.addWidget(self.profile_button)
        button_row.addWidget(self.logout_button)
        button_row.addStretch()
        layout.addLayout(button_row)

        self.status_label = QLabel("Ready.")
        layout.addWidget(self.status_label)

        token_label = QLabel("Stored JWT Token")
        layout.addWidget(token_label)

        self.token_output = QPlainTextEdit()
        self.token_output.setReadOnly(True)
        self.token_output.setPlaceholderText("The saved JWT token will appear here.")
        layout.addWidget(self.token_output, stretch=1)

        profile_label = QLabel("Authenticated User (/me Response)")
        layout.addWidget(profile_label)

        self.profile_output = QPlainTextEdit()
        self.profile_output.setReadOnly(True)
        self.profile_output.setPlaceholderText("Protected API response will appear here.")
        layout.addWidget(self.profile_output, stretch=1)

    def _set_busy(self, busy: bool) -> None:
        self.login_button.setEnabled(not busy)
        self.profile_button.setEnabled(not busy)
        self.logout_button.setEnabled(not busy)

    def _run_task(
        self,
        task: Callable[[], Any],
        on_success: Callable[[Any], None],
        busy_message: str,
    ) -> None:
        if self._worker and self._worker.isRunning():
            return

        self._set_busy(True)
        self.status_label.setText(busy_message)
        self._worker = ApiWorker(task)
        self._worker.succeeded.connect(on_success)
        self._worker.failed.connect(self._on_worker_error)
        self._worker.finished.connect(lambda: self._set_busy(False))
        self._worker.start()

    def _login(self) -> None:
        self.client.base_url = self.url_input.text().strip().rstrip("/")
        email = self.email_input.text().strip()
        password = self.password_input.text()

        self._run_task(
            task=lambda: self.client.login_user(email=email, password=password),
            on_success=self._on_login_success,
            busy_message="Logging in...",
        )

    def _fetch_profile(self) -> None:
        self.client.base_url = self.url_input.text().strip().rstrip("/")
        self._run_task(
            task=self.client.get_current_user,
            on_success=self._on_profile_success,
            busy_message="Fetching authenticated profile...",
        )

    def _clear_token(self) -> None:
        self.client.clear_token()
        self.profile_output.clear()
        self._refresh_token_display()
        self.status_label.setText("Stored token cleared.")

    def _on_login_success(self, result: LoginResult) -> None:
        self._refresh_token_display()
        self.status_label.setText(
            f"Login successful. Token valid for {result.expires_in // 60} minutes."
        )

    def _on_profile_success(self, profile: dict[str, Any]) -> None:
        self.profile_output.setPlainText(json.dumps(profile, indent=2))
        self.status_label.setText("Protected request completed successfully.")

    def _on_worker_error(self, message: str) -> None:
        self.status_label.setText(message)
        QMessageBox.warning(self, "Authentication Error", message)

    def _refresh_token_display(self) -> None:
        self.token_output.setPlainText(self.client.load_token() or "")


def main() -> int:
    """Start the standalone PyQt auth demo."""
    app = QApplication(sys.argv)
    window = AuthDemoWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

