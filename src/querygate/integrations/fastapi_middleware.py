"""
QueryGate FastAPI Middleware.

Provides plug-and-play middleware for FastAPI applications that:
- Validates SQL from JSON request bodies containing a "sql" field
- Assigns request IDs
- Collects metrics
- Enforces rate limits
- Logs requests with audit trail
"""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable
from typing import Any, cast

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from ..audit import AuditLogger
from ..config import QueryGateConfig, load_config
from ..metrics import get_metrics
from ..policies import SecurityPolicy
from ..rate_limit import RateLimitConfig, RateLimiter
from ..validator import ASTValidator


class QueryGateFastAPIMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware for QueryGate SQL validation.

    Features:
    - SQL validation from JSON request bodies with "sql" field
    - Request ID assignment (X-Request-ID header)
    - Metrics collection
    - Rate limiting per client IP
    - Structured audit logging
    - Telemetry headers

    Usage:
        from querygate.integrations.fastapi_middleware import QueryGateFastAPIMiddleware
        app.add_middleware(QueryGateFastAPIMiddleware)

    Or with custom config:
        from querygate.config import QueryGateConfig
        config = QueryGateConfig()
        app.add_middleware(QueryGateFastAPIMiddleware, config=config)
    """

    # Paths that should not be SQL-validated
    _SKIP_PATHS = frozenset({"/", "/docs", "/redoc", "/openapi.json"})

    def __init__(
        self,
        app: Any,
        config: QueryGateConfig | None = None,
        policy: SecurityPolicy | None = None,
        rate_limit_per_minute: int | None = None,
        validate_sql: bool = True,
    ) -> None:
        super().__init__(app)
        self._config = config or load_config()
        self._validate_sql = validate_sql

        effective_policy = policy or self._config.build_policy()
        self._validator = ASTValidator(effective_policy) if validate_sql else None

        self._rate_limiter = RateLimiter(
            RateLimitConfig(
                requests_per_minute=rate_limit_per_minute
                or self._config.rate_limit.requests_per_minute
            )
        )
        self._metrics = get_metrics()
        self._audit = AuditLogger(
            redact_sql=self._config.audit.redact_sql
        )

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request through middleware."""
        start_time = time.monotonic()

        # Generate request ID
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        # Rate limiting
        client_ip = request.client.host if request.client else "unknown"
        rate_key = client_ip

        if not self._rate_limiter.allow(rate_key):
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded", "request_id": request_id},
            )

        # Track request
        self._metrics.requests_total.inc()

        # SQL validation from request body (for POST/PUT/PATCH with JSON)
        sql_to_validate = None
        if (
            self._validate_sql
            and request.method in ("POST", "PUT", "PATCH")
            and request.url.path not in self._SKIP_PATHS
            and "application/json" in (request.headers.get("content-type") or "")
        ):
            try:
                body = await request.body()
                if body:
                    payload = json.loads(body)
                    if isinstance(payload, dict) and "sql" in payload:
                        sql_to_validate = payload["sql"]
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass

        # Validate SQL if present
        sql_decision = "allowed"
        sql_violations: list[str] = []
        if sql_to_validate and self._validator:
            validation = self._validator.validate(sql_to_validate)
            if not validation.is_valid:
                sql_decision = "rejected"
                sql_violations = [v.message for v in validation.violations]

                duration_ms = (time.monotonic() - start_time) * 1000
                self._record_audit(
                    sql=sql_to_validate,
                    decision="rejected",
                    client_ip=client_ip,
                    request_id=request_id,
                    duration_ms=duration_ms,
                    status_code=400,
                )
                self._metrics.rejected_total.inc()

                return JSONResponse(
                    status_code=400,
                    content={
                        "error": "SQL validation failed",
                        "detail": sql_violations[0] if sql_violations else "Invalid SQL",
                        "violations": sql_violations,
                        "request_id": request_id,
                    },
                )

        # Process request
        try:
            response = await call_next(request)
        except Exception:
            self._metrics.rejected_total.inc()
            raise

        # Calculate duration
        duration_ms = (time.monotonic() - start_time) * 1000

        # Add headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

        # Log request
        log_sql = sql_to_validate or request.url.path
        self._record_audit(
            sql=log_sql,
            decision=sql_decision if sql_to_validate else "allowed",
            client_ip=client_ip,
            request_id=request_id,
            duration_ms=duration_ms,
            status_code=response.status_code,
        )

        return cast(Response, response)

    def _record_audit(
        self,
        sql: str,
        decision: str,
        client_ip: str,
        request_id: str,
        duration_ms: float,
        status_code: int,
    ) -> None:
        """Record an audit event."""
        from ..cache import normalize_sql

        event = self._audit.create_event(
            sql=sql,
            normalized_sql=normalize_sql(sql) if len(sql) < 10000 else sql[:10000],
            decision=decision,
            policy="http",
            duration_ms=duration_ms,
            user_id=client_ip,
            request_id=request_id,
        )
        self._audit.log(event)
