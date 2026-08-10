"""
QueryGate API Error Types.

Structured API errors with stable machine-readable error codes.
"""

from __future__ import annotations

from fastapi import HTTPException


class APIError(HTTPException):
    """
    HTTP exception carrying a stable machine-readable error code.

    The code is surfaced as the ``error`` field of the error response body.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        detail: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.code = code
        super().__init__(status_code=status_code, detail=detail, headers=headers)
