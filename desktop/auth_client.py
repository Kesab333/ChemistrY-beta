"""Production desktop authentication client for ChemistrY."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

from core.app_storage import get_app_storage_file


DEFAULT_BASE_URL = "https://physicx-api.onrender.com"
DEFAULT_TIMEOUT = 15.0
log = logging.getLogger("ChemistrY.desktop.auth")


class AuthClientError(Exception):
    """Base error for desktop authentication problems."""


class InvalidCredentialsError(AuthClientError):
    """Raised when the server rejects the current token or credentials."""


class ServerUnavailableError(AuthClientError):
    """Raised when the backend is offline or unreachable."""


class RequestTimeoutError(AuthClientError):
    """Raised when an API request takes too long."""


class APIResponseError(AuthClientError):
    """Raised for non-success API responses other than invalid login."""


@dataclass(slots=True)
class LoginResult:
    """Result returned after a successful login."""

    access_token: str
    token_type: str
    expires_in: int


def _default_token_store() -> Path:
    """Return the expected token file path in AppData/ChemistrY/token.json."""
    return get_app_storage_file("token.json")


def _extract_error_message(response: requests.Response) -> str:
    """Try to read the API's JSON error message, falling back gracefully."""
    try:
        payload = response.json()
    except ValueError:
        return f"Request failed with status code {response.status_code}."

    if isinstance(payload, dict):
        return str(
            payload.get("message")
            or payload.get("detail")
            or f"Request failed with status code {response.status_code}."
        )

    return f"Request failed with status code {response.status_code}."


class APIClient:
    """Shared HTTP plumbing used by the desktop service clients."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> requests.Response:
        """Send an HTTP request and normalize network exceptions."""
        request_headers = {"Accept": "application/json", **(headers or {})}
        if token:
            request_headers["Authorization"] = f"Bearer {token}"

        url = f"{self.base_url}{path}"
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=request_headers,
                timeout=self.timeout,
                **kwargs,
            )
        except requests.exceptions.Timeout as exc:
            raise RequestTimeoutError("The request timed out. Please try again.") from exc
        except requests.exceptions.ConnectionError as exc:
            raise ServerUnavailableError(
                "The ChemistrY licensing server is not reachable."
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise APIResponseError(f"Unexpected network error: {exc}") from exc

        return response

    def parse_json(self, response: requests.Response) -> dict[str, Any]:
        """Return parsed JSON or raise a friendly API error."""
        try:
            payload = response.json()
        except ValueError as exc:
            raise APIResponseError("The server returned an invalid JSON response.") from exc

        if not isinstance(payload, dict):
            raise APIResponseError("The server returned an unexpected response shape.")
        return payload


class AuthClient(APIClient):
    """Client wrapper used by the ChemistrY desktop UI."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        token_store: Path | None = None,
    ) -> None:
        super().__init__(base_url=base_url, timeout=timeout)
        self.token_store = token_store or _default_token_store()
        self.token: str | None = None
        self.load_token()

    def login_user(self, email: str, password: str) -> LoginResult:
        """Authenticate with the backend and persist the returned JWT."""
        response = self.request(
            "POST",
            "/login",
            json={"email": email, "password": password},
            headers={"Content-Type": "application/json"},
        )

        if response.status_code == 401:
            raise InvalidCredentialsError(_extract_error_message(response))
        if response.status_code >= 400:
            raise APIResponseError(_extract_error_message(response))

        data = self.parse_json(response)
        access_token = str(data["access_token"])
        token_type = str(data.get("token_type", "bearer"))
        expires_in = int(data.get("expires_in", 0))
        self.token = access_token
        self.save_token(access_token, token_type=token_type, expires_in=expires_in)
        log.info("Login success for %s", email)
        return LoginResult(
            access_token=access_token,
            token_type=token_type,
            expires_in=expires_in,
        )

    def get_current_user(self) -> dict[str, Any]:
        """Call the protected /me endpoint using the stored JWT token."""
        if not self.token:
            raise AuthClientError("No access token found. Please log in first.")

        response = self.request("GET", "/me", token=self.token)
        if response.status_code == 401:
            raise InvalidCredentialsError(_extract_error_message(response))
        if response.status_code >= 400:
            raise APIResponseError(_extract_error_message(response))
        return self.parse_json(response)

    def save_token(
        self,
        token: str,
        *,
        token_type: str = "bearer",
        expires_in: int | None = None,
    ) -> None:
        """Persist the access token to disk without storing any password."""
        self.token_store.parent.mkdir(parents=True, exist_ok=True)
        self.token_store.write_text(
            json.dumps(
                {
                    "access_token": token,
                    "token_type": token_type,
                    "expires_in": expires_in,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        try:
            os.chmod(self.token_store, 0o600)
        except OSError:
            pass

    def load_token(self) -> str | None:
        """Load a previously stored JWT token from disk."""
        if not self.token_store.exists():
            self.token = None
            return None

        try:
            payload = json.loads(self.token_store.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.token = None
            return None

        access_token = payload.get("access_token")
        self.token = access_token if isinstance(access_token, str) and access_token else None
        return self.token

    def clear_token(self) -> None:
        """Remove the stored token when the user logs out."""
        self.token = None
        try:
            self.token_store.unlink(missing_ok=True)
        except OSError:
            pass


def login_user(
    email: str,
    password: str,
    base_url: str = DEFAULT_BASE_URL,
) -> str:
    """Beginner-friendly helper that logs in and returns the JWT token."""
    client = AuthClient(base_url=base_url)
    result = client.login_user(email=email, password=password)
    return result.access_token
