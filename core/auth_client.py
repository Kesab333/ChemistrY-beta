"""Compatibility wrapper for the transportable desktop auth service."""

from desktop.auth_client import (
    APIClient,
    APIResponseError,
    AuthClient,
    AuthClientError,
    InvalidCredentialsError,
    LoginResult,
    RequestTimeoutError,
    ServerUnavailableError,
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    login_user,
)

__all__ = [
    "APIClient",
    "APIResponseError",
    "AuthClient",
    "AuthClientError",
    "DEFAULT_BASE_URL",
    "DEFAULT_TIMEOUT",
    "InvalidCredentialsError",
    "LoginResult",
    "RequestTimeoutError",
    "ServerUnavailableError",
    "login_user",
]
