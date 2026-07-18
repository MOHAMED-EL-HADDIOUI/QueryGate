"""
QueryGate API Module.

Provides FastAPI-based REST API for QueryGate.
"""

from .app import create_app, app
from .routes import router
from .schemas import (
    ValidateRequest,
    ValidateResponse,
    ExecuteRequest,
    ExecutionResponse,
    HealthResponse,
    VersionResponse,
)
from .dependencies import get_config, get_middleware, get_validator

__all__ = [
    "create_app",
    "app",
    "router",
    "ValidateRequest",
    "ValidateResponse",
    "ExecuteRequest",
    "ExecutionResponse",
    "HealthResponse",
    "VersionResponse",
    "get_config",
    "get_middleware",
    "get_validator",
]
