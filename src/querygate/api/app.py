"""
QueryGate FastAPI Application.

Creates and configures the FastAPI application.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .. import __version__
from ..exceptions import QueryGateError
from .dependencies import get_config, reset_globals
from .routes import router

logger = logging.getLogger("querygate.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager."""
    logger.info("QueryGate API starting up (version=%s)", __version__)
    reset_globals()
    yield
    logger.info("QueryGate API shutting down")


def create_app(
    title: str = "QueryGate API",
    description: str = "Safe Text-to-SQL Guardrails - Production Security Gateway",
    version: str = __version__,
    debug: bool = False,
) -> FastAPI:
    """
    Create and configure the QueryGate FastAPI application.

    Args:
        title: API title.
        description: API description.
        version: API version.
        debug: Enable debug mode.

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

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers
    @app.exception_handler(QueryGateError)
    async def querygate_error_handler(request: Request, exc: QueryGateError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=400,
            content={
                "error": "QueryGate error",
                "detail": str(exc),
                "request_id": request_id,
            },
        )

    @app.exception_handler(Exception)
    async def general_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception")
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": "An unexpected error occurred" if not debug else str(exc),
                "request_id": request_id,
            },
        )

    # Include routes
    app.include_router(router, prefix="/api/v1")

    return app


# Default application instance
app = create_app()
