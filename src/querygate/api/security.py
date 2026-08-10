"""
QueryGate API Authentication.

API-key based authentication with constant-time comparison and a separate
admin scope for policy mutation endpoints.

Behavior:
- When ``QUERYGATE_API_KEY`` (or the ``create_app(api_key=...)`` parameter) is
  set, all query endpoints require the ``X-API-Key`` header.
- When no key is configured, authentication is disabled with a prominent
  startup warning. Shipped deployment manifests always configure a key.
- Admin endpoints (``PUT /policy``) require the admin key. When no separate
  admin key is configured, the regular API key grants admin access.
"""

from __future__ import annotations

import hmac
import logging

from fastapi import Header

from .errors import APIError

logger = logging.getLogger("querygate.api.security")

API_KEY_HEADER = "X-API-Key"

_UNAUTHORIZED = APIError(
    status_code=401,
    code="unauthorized",
    detail="API key required. Provide the X-API-Key header.",
    headers={"WWW-Authenticate": "API-Key"},
)
_INVALID_KEY = APIError(
    status_code=401,
    code="invalid_api_key",
    detail="Invalid API key.",
    headers={"WWW-Authenticate": "API-Key"},
)
_FORBIDDEN = APIError(
    status_code=403,
    code="forbidden",
    detail="Admin credentials required for this operation.",
)


def _constant_time_equal(a: str, b: str) -> bool:
    """Compare two strings in constant time."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


class ApiKeyAuthenticator:
    """Holds the effective API keys and verifies credentials."""

    def __init__(
        self,
        api_key: str | None = None,
        admin_api_key: str | None = None,
    ) -> None:
        self.api_key = api_key
        self.admin_api_key = admin_api_key or api_key

    @property
    def enabled(self) -> bool:
        return self.api_key is not None and self.api_key != ""

    def verify(self, provided: str | None) -> bool:
        """Verify a regular API key."""
        if not self.enabled:
            return True
        if not provided:
            return False
        return _constant_time_equal(provided, self.api_key or "")

    def verify_admin(self, provided: str | None) -> bool:
        """Verify an admin API key."""
        if not self.enabled:
            return True
        if not provided:
            return False
        return _constant_time_equal(provided, self.admin_api_key or "")


def get_authenticator() -> ApiKeyAuthenticator:
    """Get the global authenticator (configured by create_app)."""
    from .dependencies import get_authenticator as _get

    return _get()


def require_api_key(x_api_key: str | None = Header(default=None, alias=API_KEY_HEADER)) -> str | None:
    """
    FastAPI dependency requiring a valid API key.

    Returns the authenticated key, or raises 401. When authentication is
    disabled (no key configured) this is a no-op.
    """
    authenticator = get_authenticator()
    if not authenticator.verify(x_api_key):
        if not x_api_key:
            raise _UNAUTHORIZED
        raise _INVALID_KEY
    return x_api_key


def require_admin(x_api_key: str | None = Header(default=None, alias=API_KEY_HEADER)) -> str | None:
    """
    FastAPI dependency requiring admin credentials.

    Admin access is granted by the admin API key, or by the regular API key
    when no separate admin key is configured. Raises 401/403 on failure.
    """
    authenticator = get_authenticator()
    if not authenticator.enabled:
        return None
    if not x_api_key:
        raise _UNAUTHORIZED
    if not authenticator.verify_admin(x_api_key):
        if authenticator.verify(x_api_key):
            raise _FORBIDDEN
        raise _INVALID_KEY
    return x_api_key
