"""
QueryGate API Routes.

FastAPI route handlers for QueryGate endpoints.
"""

from __future__ import annotations

import sys
import time

from fastapi import APIRouter, Depends, Request, Response

from .. import __version__
from ..policies import SecurityPolicy
from .dependencies import (
    get_config,
    get_executor,
    get_metrics_collector,
    get_middleware,
    get_policy,
    set_policy,
)
from .errors import APIError
from .schemas import (
    ExecuteRequest,
    ExecutionResponse,
    HealthResponse,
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
from .security import require_admin, require_api_key

router = APIRouter()

# HTTP status codes for execution error codes (SE-08: structured errors).
_EXECUTION_ERROR_STATUS: dict[str, int] = {
    "timeout": 504,
    "connection_error": 502,
    "permission_denied": 403,
    "syntax_error": 400,
}


def _raise_http(status_code: int, error: str, detail: str) -> APIError:
    """Raise a structured HTTP exception."""
    return APIError(
        status_code=status_code,
        code=error,
        detail=detail,
        headers={"X-QueryGate-Error": error},
    )


@router.post(
    "/validate",
    response_model=ValidateResponse,
    summary="Validate SQL query",
    description="Validate a SQL query against security policies without execution.",
    responses={
        200: {"description": "Validation result"},
        401: {"description": "API key required or invalid"},
        429: {"description": "Rate limit exceeded"},
        500: {"description": "Internal server error"},
    },
)
async def validate_sql(
    request: ValidateRequest,
    http_request: Request,
    _: str | None = Depends(require_api_key),
) -> ValidateResponse:
    """
    Validate a SQL query.

    Checks the query against security policies and returns validation results.
    Optionally executes the query if validation passes.
    """
    start_time = time.monotonic()
    request_id = http_request.state.request_id

    # Validation (includes rate limiting, caching, audit, metrics)
    middleware = get_middleware()
    response = middleware.process(
        sql=request.sql,
        user_id=request.user_id,
        request_id=request_id,
    )

    duration_ms = (time.monotonic() - start_time) * 1000

    if response.message == "Rate limit exceeded. Please try again later.":
        raise _raise_http(429, "rate_limited", "Rate limit exceeded")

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
        executor = get_executor()
        # By design: SQL is AST-validated (validator.py) before execution against a read-only DB role (readonly.py).
        # nosemgrep: python.django.security.injection.sql.sql-injection-using-db-cursor-execute.sql-injection-db-cursor-execute
        exec_result = executor.execute(request.sql)
        execution = ExecutionResponse(
            success=exec_result.success,
            columns=exec_result.columns,
            rows=exec_result.rows,
            row_count=exec_result.row_count,
            execution_time_ms=exec_result.execution_time_ms,
            error=exec_result.error,
            error_code=exec_result.error_code,
            truncated=exec_result.truncated,
            max_rows=exec_result.max_rows,
        )

    return ValidateResponse(
        valid=response.success,
        sql=request.sql,
        statement_type=response.validation.statement_type,
        violations=violations,
        execution=execution,
        message=response.message,
        rejection=(
            response.rejection.model_dump(exclude_none=True)
            if response.rejection is not None
            else None
        ),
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
        401: {"description": "API key required or invalid"},
        403: {"description": "Database denied permission"},
        429: {"description": "Rate limit exceeded"},
        502: {"description": "Database connection failed"},
        504: {"description": "Query timed out"},
        500: {"description": "Internal server error"},
    },
)
async def execute_sql(
    request: ExecuteRequest,
    http_request: Request,
    _: str | None = Depends(require_api_key),
) -> ExecutionResponse:
    """
    Execute a SQL query.

    Validates the query first, then executes if valid.
    """
    request_id = http_request.state.request_id

    # Validation (includes rate limiting, caching, audit, metrics)
    middleware = get_middleware()
    response = middleware.process(
        sql=request.sql,
        user_id=request.user_id,
        request_id=request_id,
    )

    if response.message == "Rate limit exceeded. Please try again later.":
        raise _raise_http(429, "rate_limited", "Rate limit exceeded")

    if not response.success:
        first_violation = response.validation.violations[0] if response.validation.violations else None
        detail = first_violation.message if first_violation else "Validation failed"
        raise _raise_http(400, "validation_failed", detail)

    # Execution
    executor = get_executor()
    # By design: SQL is AST-validated (validator.py) before execution against a read-only DB role (readonly.py).
    # nosemgrep: python.django.security.injection.sql.sql-injection-using-db-cursor-execute.sql-injection-db-cursor-execute
    result = executor.execute(request.sql, timeout_seconds=request.timeout_seconds)

    if not result.success and result.error_code:
        status = _EXECUTION_ERROR_STATUS.get(result.error_code, 500)
        raise _raise_http(status, result.error_code, result.error or "Execution failed")

    return ExecutionResponse(
        success=result.success,
        columns=result.columns,
        rows=result.rows,
        row_count=result.row_count,
        execution_time_ms=result.execution_time_ms,
        error=result.error,
        error_code=result.error_code,
        truncated=result.truncated,
        max_rows=result.max_rows,
    )


@router.post(
    "/validate-many",
    response_model=ValidateManyResponse,
    summary="Validate multiple SQL queries",
    description="Validate multiple SQL queries in a single request.",
    responses={
        200: {"description": "Batch validation results"},
        401: {"description": "API key required or invalid"},
        429: {"description": "Rate limit exceeded"},
    },
)
async def validate_many(
    request: ValidateManyRequest,
    http_request: Request,
    _: str | None = Depends(require_api_key),
) -> ValidateManyResponse:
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
        from .dependencies import get_cache

        _ = get_cache().size

    return HealthResponse(
        status="ready",
        version=__version__,
    )


@router.get(
    "/metrics",
    response_class=Response,
    summary="Get metrics",
    description="Returns metrics in the Prometheus text exposition format.",
    responses={
        200: {"description": "Prometheus metrics in text format"},
    },
)
async def get_metrics_endpoint() -> Response:
    """Metrics endpoint for Prometheus scraping."""
    collector = get_metrics_collector()
    return Response(
        content=collector.to_prometheus_text(),
        media_type="text/plain; version=0.0.4",
    )


@router.get(
    "/policy",
    response_model=PolicyResponse,
    summary="Get current policy",
    description="Returns the current security policy configuration.",
    responses={
        200: {"description": "Current policy"},
        401: {"description": "API key required or invalid"},
    },
)
async def get_policy_endpoint(
    _: str | None = Depends(require_api_key),
) -> PolicyResponse:
    """Get current security policy."""
    policy = get_policy()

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
    responses={
        200: {"description": "Updated policy"},
        401: {"description": "API key required or invalid"},
        403: {"description": "Admin key required"},
    },
)
async def update_policy_endpoint(
    request: UpdatePolicyRequest,
    _: str | None = Depends(require_admin),
) -> PolicyResponse:
    """Update security policy."""
    current = get_policy()
    updated = SecurityPolicy(
        allowed_tables=(
            request.allowed_tables if request.allowed_tables is not None else current.allowed_tables
        ),
        blocked_tables=(
            request.blocked_tables if request.blocked_tables is not None else current.blocked_tables
        ),
        allowed_schemas=(
            request.allowed_schemas
            if request.allowed_schemas is not None
            else current.allowed_schemas
        ),
        blocked_schemas=(
            request.blocked_schemas
            if request.blocked_schemas is not None
            else current.blocked_schemas
        ),
        blocked_functions=(
            request.blocked_functions
            if request.blocked_functions is not None
            else current.blocked_functions
        ),
        allow_updates=(
            request.allow_updates if request.allow_updates is not None else current.allow_updates
        ),
        allow_inserts=(
            request.allow_inserts if request.allow_inserts is not None else current.allow_inserts
        ),
        allow_deletes=(
            request.allow_deletes if request.allow_deletes is not None else current.allow_deletes
        ),
        allow_multiple_statements=(
            request.allow_multiple_statements
            if request.allow_multiple_statements is not None
            else current.allow_multiple_statements
        ),
    )

    set_policy(updated)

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
