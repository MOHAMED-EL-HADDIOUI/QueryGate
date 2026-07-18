"""
QueryGate API Routes.

FastAPI route handlers for QueryGate endpoints.
"""

from __future__ import annotations

import sys
import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from .. import __version__
from ..exceptions import QueryGateError
from ..models import ValidationStatus
from .dependencies import (
    get_audit_logger,
    get_cache,
    get_config,
    get_metrics_collector,
    get_middleware,
    get_rate_limiter,
    get_validator,
    reset_globals,
)
from .schemas import (
    ErrorResponse,
    ExecuteRequest,
    ExecutionResponse,
    HealthResponse,
    MetricsResponse,
    PolicyResponse,
    UpdatePolicyRequest,
    ValidateManyRequest,
    ValidateManyResponse,
    ValidateRequest,
    ValidateResponse,
    ValidationResponse,
    VersionResponse,
    ViolationResponse,
)

router = APIRouter()


@router.post(
    "/validate",
    response_model=ValidateResponse,
    summary="Validate SQL query",
    description="Validate a SQL query against security policies without execution.",
    responses={
        200: {"description": "Validation result"},
        429: {"description": "Rate limit exceeded"},
        500: {"description": "Internal server error"},
    },
)
async def validate_sql(request: ValidateRequest) -> ValidateResponse:
    """
    Validate a SQL query.

    Checks the query against security policies and returns validation results.
    Optionally executes the query if validation passes.
    """
    start_time = time.monotonic()
    request_id = str(uuid.uuid4())

    # Rate limiting
    if request.user_id:
        rate_limiter = get_rate_limiter()
        if not rate_limiter.allow(request.user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Validation
    middleware = get_middleware()
    response = middleware.process(
        sql=request.sql,
        user_id=request.user_id,
        request_id=request_id,
    )

    duration_ms = (time.monotonic() - start_time) * 1000

    # Build violations
    violations = [
        ViolationResponse(
            violation_type=v.violation_type.value,
            message=v.message,
            details=v.details,
        )
        for v in response.validation.violations
    ]

    # Execute if requested and valid
    execution = None
    if request.execute and response.success:
        try:
            from ..readonly import ReadOnlyExecutor

            executor = ReadOnlyExecutor()
            exec_result = executor.execute(request.sql)
            execution = ExecutionResponse(
                success=exec_result.success,
                columns=exec_result.columns,
                rows=exec_result.rows,
                row_count=exec_result.row_count,
                execution_time_ms=exec_result.execution_time_ms,
                error=exec_result.error,
            )
        except Exception as e:
            execution = ExecutionResponse(
                success=False,
                error=str(e),
            )

    return ValidateResponse(
        valid=response.success,
        sql=request.sql,
        statement_type=response.validation.statement_type,
        violations=violations,
        execution=execution,
        message=response.message,
        duration_ms=duration_ms,
    )


@router.post(
    "/execute",
    response_model=ExecutionResponse,
    summary="Execute SQL query",
    description="Validate and execute a SQL query.",
    responses={
        200: {"description": "Execution result"},
        400: {"description": "Validation failed"},
        429: {"description": "Rate limit exceeded"},
        500: {"description": "Internal server error"},
    },
)
async def execute_sql(request: ExecuteRequest) -> ExecutionResponse:
    """
    Execute a SQL query.

    Validates the query first, then executes if valid.
    """
    # Rate limiting
    if request.user_id:
        rate_limiter = get_rate_limiter()
        if not rate_limiter.allow(request.user_id):
            raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Validation
    validator = get_validator()
    validation = validator.validate(request.sql)

    if not validation.is_valid:
        first_violation = validation.violations[0] if validation.violations else None
        error_msg = first_violation.message if first_violation else "Validation failed"
        raise HTTPException(status_code=400, detail=error_msg)

    # Execution
    try:
        from ..readonly import ReadOnlyExecutor

        executor = ReadOnlyExecutor()
        result = executor.execute(request.sql, timeout_seconds=request.timeout_seconds)

        return ExecutionResponse(
            success=result.success,
            columns=result.columns,
            rows=result.rows,
            row_count=result.row_count,
            execution_time_ms=result.execution_time_ms,
            error=result.error,
        )
    except Exception as e:
        return ExecutionResponse(
            success=False,
            error=str(e),
        )


@router.post(
    "/validate-many",
    response_model=ValidateManyResponse,
    summary="Validate multiple SQL queries",
    description="Validate multiple SQL queries in a single request.",
    responses={
        200: {"description": "Batch validation results"},
        429: {"description": "Rate limit exceeded"},
    },
)
async def validate_many(request: ValidateManyRequest) -> ValidateManyResponse:
    """
    Validate multiple SQL queries.

    Returns per-query validation results and a summary.
    """
    middleware = get_middleware()
    result = middleware.validate_many(
        queries=request.queries,
        user_id=request.user_id,
    )

    results = [
        ValidationResponse(
            valid=r["valid"],
            sql=r["sql"],
            message=r.get("message"),
        )
        for r in result["results"]
    ]

    return ValidateManyResponse(
        results=results,
        summary=result["summary"],
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Returns service health status.",
)
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version=__version__,
    )


@router.get(
    "/ready",
    response_model=HealthResponse,
    summary="Readiness check",
    description="Returns service readiness status.",
)
async def readiness_check() -> HealthResponse:
    """Readiness check endpoint."""
    # Check if dependencies are available
    config = get_config()
    if config.cache.enabled:
        cache = get_cache()
        # Simple cache health check
        _ = cache.size

    return HealthResponse(
        status="ready",
        version=__version__,
    )


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    summary="Get metrics",
    description="Returns Prometheus-compatible metrics.",
)
async def get_metrics_endpoint() -> MetricsResponse:
    """Metrics endpoint for Prometheus scraping."""
    collector = get_metrics_collector()
    return MetricsResponse(metrics=collector.get_metrics())


@router.get(
    "/policy",
    response_model=PolicyResponse,
    summary="Get current policy",
    description="Returns the current security policy configuration.",
)
async def get_policy_endpoint() -> PolicyResponse:
    """Get current security policy."""
    from ..policies import SecurityPolicy

    config = get_config()
    policy = config.build_policy()

    return PolicyResponse(
        allowed_tables=policy.allowed_tables,
        blocked_tables=policy.blocked_tables,
        allowed_schemas=policy.allowed_schemas,
        blocked_schemas=policy.blocked_schemas,
        blocked_functions=policy.blocked_functions,
        allow_updates=policy.allow_updates,
        allow_inserts=policy.allow_inserts,
        allow_deletes=policy.allow_deletes,
        allow_multiple_statements=policy.allow_multiple_statements,
    )


@router.put(
    "/policy",
    response_model=PolicyResponse,
    summary="Update policy",
    description="Update the security policy configuration. Resets global middleware.",
)
async def update_policy_endpoint(request: UpdatePolicyRequest) -> PolicyResponse:
    """Update security policy."""
    from ..policies import SecurityPolicy

    current = get_config().build_policy()
    updated = SecurityPolicy(
        allowed_tables=request.allowed_tables if request.allowed_tables is not None else current.allowed_tables,
        blocked_tables=request.blocked_tables if request.blocked_tables is not None else current.blocked_tables,
        allowed_schemas=request.allowed_schemas if request.allowed_schemas is not None else current.allowed_schemas,
        blocked_schemas=request.blocked_schemas if request.blocked_schemas is not None else current.blocked_schemas,
        blocked_functions=request.blocked_functions if request.blocked_functions is not None else current.blocked_functions,
        allow_updates=request.allow_updates if request.allow_updates is not None else current.allow_updates,
        allow_inserts=request.allow_inserts if request.allow_inserts is not None else current.allow_inserts,
        allow_deletes=request.allow_deletes if request.allow_deletes is not None else current.allow_deletes,
        allow_multiple_statements=request.allow_multiple_statements if request.allow_multiple_statements is not None else current.allow_multiple_statements,
    )

    reset_globals()

    return PolicyResponse(
        allowed_tables=updated.allowed_tables,
        blocked_tables=updated.blocked_tables,
        allowed_schemas=updated.allowed_schemas,
        blocked_schemas=updated.blocked_schemas,
        blocked_functions=updated.blocked_functions,
        allow_updates=updated.allow_updates,
        allow_inserts=updated.allow_inserts,
        allow_deletes=updated.allow_deletes,
        allow_multiple_statements=updated.allow_multiple_statements,
    )


@router.get(
    "/version",
    response_model=VersionResponse,
    summary="Get version",
    description="Returns version and build information.",
)
async def get_version() -> VersionResponse:
    """Version information endpoint."""
    import sqlglot

    return VersionResponse(
        version=__version__,
        python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        sqlglot_version=sqlglot.__version__,
        features=[
            "AST-based validation",
            "LRU cache",
            "Rate limiting",
            "Audit logging",
            "Prometheus metrics",
            "OpenTelemetry",
            "Multi-database support",
        ],
    )
