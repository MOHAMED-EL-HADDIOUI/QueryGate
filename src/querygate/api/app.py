"""
QueryGate FastAPI Application.

Creates and configures the FastAPI application.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .. import __version__
from ..exceptions import QueryGateError
from .dependencies import configure_auth, get_config, reset_globals
from .routes import router

logger = logging.getLogger("querygate.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    logger.info("QueryGate API starting up (version=%s)", __version__)
    reset_globals()
    from .dependencies import get_authenticator

    if not get_authenticator().enabled:
        logger.warning(
            "Authentication is DISABLED: no QUERYGATE_API_KEY configured. "
            "Set QUERYGATE_API_KEY before deploying outside a trusted network."
        )
    yield
    logger.info("QueryGate API shutting down")


def create_app(
    title: str = "QueryGate API",
    description: str = "Safe Text-to-SQL Guardrails - Production Security Gateway",
    version: str = __version__,
    debug: bool = False,
    api_key: str | None = None,
    admin_api_key: str | None = None,
) -> FastAPI:
    """
    Create and configure the QueryGate FastAPI application.

    Args:
        title: API title.
        description: API description.
        version: API version.
        debug: Enable debug mode.
        api_key: API key required for query endpoints (falls back to the
            QUERYGATE_API_KEY environment variable). When neither is set,
            authentication is disabled with a warning.
        admin_api_key: Admin key required for policy mutation (falls back to
            QUERYGATE_ADMIN_API_KEY, then to the API key itself).

    Returns:
        Configured FastAPI application.
    """
    app = FastAPI(
        title=title,
        description=description,
        version=version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    configure_auth(api_key=api_key, admin_api_key=admin_api_key)

    # CORS: explicit origins only. Wildcards are rejected at config load.
    config = get_config()
    if config.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=config.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        """Attach a request ID to every request and response."""
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    def _error_body(request: Request, error: str, detail: str | None, status_code: int) -> dict:
        """Structured error body shared by all handlers."""
        return {
            "error": error,
            "detail": detail,
            "request_id": getattr(request.state, "request_id", None),
            "status_code": status_code,
        }

    # Exception handlers
    @app.exception_handler(QueryGateError)
    async def querygate_error_handler(request: Request, exc: QueryGateError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=_error_body(request, "querygate_error", str(exc), 400),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:

        code = getattr(exc, "code", None) or "http_error"
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(request, code, str(exc.detail), exc.status_code),
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def general_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception")
        return JSONResponse(
            status_code=500,
            content=_error_body(
                request,
                "internal_error",
                "An unexpected error occurred" if not debug else str(exc),
                500,
            ),
        )

    # Include routes
    app.include_router(router, prefix="/api/v1")

    return app


# Default application instance
app = create_app()
