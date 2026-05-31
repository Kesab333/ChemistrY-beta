"""
In-app login dialog for ChemistrY.

This dialog replaces the need to use the standalone auth demo before starting
the main application. It authenticates against the FastAPI backend and stores
the JWT token using the existing AuthClient logic.
"""

from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.auth_client import AuthClient, LoginResult
from core.design_system import DS


class LoginWorker(QThread):
    """Execute the login request without freezing the dialog UI."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, email: str, password: str, base_url: str) -> None:
        super().__init__()
        self._email = email
        self._password = password
        self._base_url = base_url

    def run(self) -> None:
        try:
            client = AuthClient(base_url=self._base_url)
            result = client.login_user(self._email, self._password)
        except Exception as exc:  # noqa: BLE001 - UI-friendly error bridge
            self.failed.emit(str(exc))
            return

        self.succeeded.emit(result)


class LoginDialog(QDialog):
    """Modal sign-in dialog shown before the main ChemistrY window opens."""

    def __init__(
        self,
        *,
        parent: QWidget | None = None,
        title: str = "ChemistrY Sign In",
        message: str = (
            "Sign in to verify your license, bind this device, and continue."
        ),
        email_hint: str = "student@chemistry.local",
    ) -> None:
        super().__init__(parent)
        self._worker: LoginWorker | None = None
        self._result: LoginResult | None = None
        self._auth_client = AuthClient()
        self._title_text = title
        self._message_text = message
        self._email_hint = email_hint
        self._build_ui()
        self._app_about_to_quit = self._shutdown_worker
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._app_about_to_quit)

    @property
    def access_token(self) -> str | None:
        """Return the JWT token obtained from a successful login."""
        if self._result is None:
            return None
        return self._result.access_token

    def _build_ui(self) -> None:
        self.setWindowTitle("ChemistrY Login")
        self.setModal(True)
        self.setMinimumWidth(520)
        self._apply_styles()

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 28)
        root.setSpacing(18)

        card = QFrame()
        card.setObjectName("authCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(16)

        eyebrow = QLabel("SECURE ACCESS")
        eyebrow.setObjectName("eyebrowLabel")
        eyebrow.setStyleSheet(
            DS.label_style(
                size=DS.FONT_SMALL,
                colour=DS.ACCENT,
                weight=DS.WEIGHT_BOLD,
            )
        )
        card_layout.addWidget(eyebrow)

        title = QLabel(self._title_text)
        title.setObjectName("titleLabel")
        title.setStyleSheet(
            DS.label_style(
                size=DS.FONT_2XL,
                colour=DS.TEXT_PRIMARY,
                weight=DS.WEIGHT_BOLD,
            )
        )
        card_layout.addWidget(title)

        subtitle = QLabel(self._message_text)
        subtitle.setObjectName("subtitleLabel")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            DS.label_style(
                size=DS.FONT_NORMAL,
                colour=DS.TEXT_SECONDARY,
            )
        )
        card_layout.addWidget(subtitle)

        self._email_input = QLineEdit()
        self._email_input.setObjectName("authInput")
        self._email_input.setPlaceholderText(self._email_hint)
        self._email_input.returnPressed.connect(self._attempt_login)
        card_layout.addWidget(self._build_field("Email Address", self._email_input))

        self._password_input = QLineEdit()
        self._password_input.setObjectName("authInput")
        self._password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._password_input.setPlaceholderText("Enter your password")
        self._password_input.returnPressed.connect(self._attempt_login)
        card_layout.addWidget(self._build_field("Password", self._password_input))

        self._status_label = QLabel("Connect to the local ChemistrY server to continue.")
        self._status_label.setObjectName("statusLabel")
        self._status_label.setWordWrap(True)
        self._status_label.setStyleSheet(
            DS.label_style(
                size=DS.FONT_SMALL,
                colour=DS.TEXT_SECONDARY,
            )
        )
        card_layout.addWidget(self._status_label)

        button_row = QHBoxLayout()
        button_row.setSpacing(10)

        self._cancel_button = QPushButton("Exit")
        self._cancel_button.setObjectName("ghostButton")
        self._cancel_button.setStyleSheet(DS.button_style(variant="ghost"))
        self._cancel_button.clicked.connect(self.reject)

        self._login_button = QPushButton("Sign In")
        self._login_button.setObjectName("primaryButton")
        self._login_button.setStyleSheet(DS.button_style(variant="default"))
        self._login_button.clicked.connect(self._attempt_login)

        button_row.addStretch()
        button_row.addWidget(self._cancel_button)
        button_row.addWidget(self._login_button)
        card_layout.addLayout(button_row)

        root.addWidget(card)
        self._email_input.setFocus()

    def _build_field(self, label_text: str, widget: QWidget) -> QWidget:
        """Build a labelled input block used by the dialog."""
        container = QWidget()
        container.setObjectName("fieldBlock")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        label = QLabel(label_text)
        label.setObjectName("fieldLabel")
        label.setStyleSheet(
            DS.label_style(
                size=DS.FONT_SMALL,
                colour=DS.TEXT_SECONDARY,
                weight=DS.WEIGHT_SEMIBOLD,
            )
        )
        layout.addWidget(label)
        layout.addWidget(widget)
        return container

    def _apply_styles(self) -> None:
        """Apply dialog-scoped styles so labels stay clean and unobstructed."""
        self.setStyleSheet(
            f"""
            QDialog {{
                background: {DS.BG_BASE};
            }}
            QFrame#authCard {{
                {DS.card_style(bg=DS.BG_SURFACE, border=DS.BORDER_GLOW)}
            }}
            QWidget#fieldBlock,
            QLabel#eyebrowLabel,
            QLabel#titleLabel,
            QLabel#subtitleLabel,
            QLabel#fieldLabel,
            QLabel#statusLabel {{
                background: transparent;
                border: none;
                outline: none;
            }}
            QLineEdit#authInput {{
                {DS.input_style()}
                min-height: 22px;
                border: 1px solid {DS.BORDER};
            }}
            QLineEdit#authInput:focus {{
                border: 1px solid {DS.BORDER_FOCUS};
            }}
            QPushButton#ghostButton,
            QPushButton#primaryButton {{
                outline: none;
            }}
            """
        )

    def _set_busy(self, busy: bool) -> None:
        """Enable or disable dialog controls while a login request runs."""
        self._email_input.setEnabled(not busy)
        self._password_input.setEnabled(not busy)
        self._cancel_button.setEnabled(not busy)
        self._login_button.setEnabled(not busy)
        if busy:
            self._login_button.setText("Signing In...")
        else:
            self._login_button.setText("Sign In")

    def _set_status(self, message: str, *, error: bool = False) -> None:
        """Update the dialog status label."""
        colour = DS.DANGER if error else DS.TEXT_SECONDARY
        self._status_label.setStyleSheet(
            DS.label_style(
                size=DS.FONT_SMALL,
                colour=colour,
                weight=DS.WEIGHT_MEDIUM if error else DS.WEIGHT_REGULAR,
            )
            + " border: none; outline: none;"
        )
        self._status_label.setText(message)

    def _attempt_login(self) -> None:
        """Validate the inputs and start the async login request."""
        if self._worker and self._worker.isRunning():
            return

        email = self._email_input.text().strip()
        password = self._password_input.text()

        if not email:
            self._set_status("Please enter your email address.", error=True)
            self._email_input.setFocus()
            return

        if not password:
            self._set_status("Please enter your password.", error=True)
            self._password_input.setFocus()
            return

        self._set_busy(True)
        self._set_status("Contacting the ChemistrY server...")
        self._worker = LoginWorker(email, password, self._auth_client.base_url)
        self._worker.succeeded.connect(self._on_login_success)
        self._worker.failed.connect(self._on_login_failure)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _on_login_success(self, result: LoginResult) -> None:
        """Store the successful login result and close the dialog."""
        self._result = result
        self.accept()

    def _on_login_failure(self, message: str) -> None:
        """Show login errors inline without closing the dialog."""
        self._password_input.selectAll()
        self._password_input.setFocus()
        self._set_status(message, error=True)

    def _on_worker_finished(self) -> None:
        self._set_busy(False)
        if self._worker is None:
            return
        self._worker.deleteLater()
        self._worker = None

    def _shutdown_worker(self) -> None:
        if self._worker is None:
            return
        if self._worker.isRunning():
            self._worker.wait(3000)
        if self._worker is not None and not self._worker.isRunning():
            self._worker.deleteLater()
            self._worker = None

    def reject(self) -> None:
        if self._worker and self._worker.isRunning() and self._result is None:
            self._set_status(
                "Please wait for the current sign-in attempt to finish.",
                error=True,
            )
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning() and self._result is None:
            self._set_status(
                "Please wait for the current sign-in attempt to finish.",
                error=True,
            )
            event.ignore()
            return
        app = QApplication.instance()
        if app is not None:
            try:
                app.aboutToQuit.disconnect(self._app_about_to_quit)
            except (TypeError, RuntimeError):
                pass
        self._shutdown_worker()
        super().closeEvent(event)

