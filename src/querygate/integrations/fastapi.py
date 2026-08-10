"""
QueryGate FastAPI Integration.

Provides dependency injection helpers for FastAPI applications.
"""

from __future__ import annotations

from typing import Any, cast

from fastapi import Request

from ..config import QueryGateConfig, load_config
from ..middleware import QueryGateMiddleware
from ..validator import ASTValidator


def get_querygate_config(request: Request) -> QueryGateConfig:
    """
    FastAPI dependency that provides QueryGate configuration.

    Usage:
        @app.get("/endpoint")
        async def endpoint(config: QueryGateConfig = Depends(get_querygate_config)):
            ...
    """
    if not hasattr(request.app.state, "querygate_config"):
        request.app.state.querygate_config = load_config()
    return cast(QueryGateConfig, request.app.state.querygate_config)


def get_querygate_middleware(request: Request) -> QueryGateMiddleware:
    """
    FastAPI dependency that provides QueryGate middleware.

    Usage:
        @app.post("/query")
        async def query(
            sql: str,
            middleware: QueryGateMiddleware = Depends(get_querygate_middleware),
        ):
            result = middleware.process(sql)
            return result
    """
    if not hasattr(request.app.state, "querygate_middleware"):
        config = get_querygate_config(request)
        policy = config.build_policy()
        request.app.state.querygate_middleware = QueryGateMiddleware(policy=policy)
    return cast(QueryGateMiddleware, request.app.state.querygate_middleware)


def get_querygate_validator(request: Request) -> ASTValidator:
    """
    FastAPI dependency that provides QueryGate validator.

    Usage:
        @app.post("/validate")
        async def validate(
            sql: str,
            validator: ASTValidator = Depends(get_querygate_validator),
        ):
            return validator.validate(sql)
    """
    if not hasattr(request.app.state, "querygate_validator"):
        config = get_querygate_config(request)
        policy = config.build_policy()
        request.app.state.querygate_validator = ASTValidator(policy=policy)
    return cast(ASTValidator, request.app.state.querygate_validator)


def validate_sql_dependency(sql: str) -> dict[str, Any]:
    """
    Standalone function for validating SQL in FastAPI dependencies.

    Usage:
        @app.post("/query")
        async def query(payload: dict = Depends(validate_sql_dependency)):
            ...
    """
    from ..middleware import QueryGateMiddleware

    middleware = QueryGateMiddleware()
    result = middleware.process(sql)

    return {
        "valid": result.success,
        "sql": sql,
        "message": result.message,
        "validation": result.validation,
    }
