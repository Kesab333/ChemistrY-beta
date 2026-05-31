"""Transportable login entrypoint for ChemistrY desktop."""

from __future__ import annotations

from core.application_context import get_active_module
from ui.auth_dialog import LoginDialog


class LoginWindow(LoginDialog):
    """Thin wrapper around the existing sign-in dialog for startup use."""

    def __init__(self, *args, **kwargs) -> None:
        title = kwargs.get("title")
        message = kwargs.get("message")
        super().__init__(*args, **kwargs)
        module = get_active_module()
        self.setWindowTitle(title or f"{module.name} Login")
        if hasattr(self, "_status_label"):
            self._status_label.setText(
                message or f"Sign in to connect to the {module.name} licensing service."
            )

