"""
QueryGate API Module.

Provides FastAPI-based REST API for QueryGate.
"""

from .app import app, create_app
from .dependencies import get_config, get_middleware, get_validator
from .routes import router
from .schemas import (
    ExecuteRequest,
    ExecutionResponse,
    HealthResponse,
    ValidateRequest,
    ValidateResponse,
    VersionResponse,
)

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
