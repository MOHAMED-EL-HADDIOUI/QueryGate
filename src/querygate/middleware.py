"""
QueryGate Middleware.

Provides middleware for request processing, validation, and logging.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from .audit import AuditLogger
from .cache import ValidationCache
from .config import QueryGateConfig
from .metrics import MetricsCollector, track_latency
from .models import QueryResponse, SQLValidationResult, ValidationStatus
from .policies import SecurityPolicy
from .rate_limit import RateLimitConfig, RateLimiter
from .validator import ASTValidator

# Identity used for rate limiting when no user is provided. Anonymous traffic
# must not be able to bypass the rate limit by omitting an identifier.
ANONYMOUS_IDENTITY = "anonymous"


@dataclass
class MiddlewareConfig:
    """Configuration for QueryGate middleware."""

    enable_cache: bool = True
    enable_metrics: bool = True
    enable_audit: bool = True
    enable_rate_limit: bool = True
    cache_size: int = 1024
    cache_ttl: float = 300.0
    cache_stats_window: int = 1000
    rate_limit_per_minute: int = 100
    rate_limit_burst: int = 20
    rate_limit_max_buckets: int = 10000
    rate_limit_idle_ttl_seconds: int = 600
    audit_max_events: int = 10000
    metrics_sample_window: int = 1000
    max_joins: int = 10
    max_nesting_depth: int = 5
    max_in_clause_size: int = 1000
    block_recursive_cte: bool = True
    block_cartesian_join: bool = True

    @classmethod
    def from_querygate_config(cls, config: QueryGateConfig) -> MiddlewareConfig:
        """Build a MiddlewareConfig from the central QueryGateConfig."""
        return cls(
            enable_cache=config.cache.enabled,
            enable_metrics=config.metrics.enabled,
            enable_audit=config.audit.enabled,
            enable_rate_limit=config.rate_limit.enabled,
            cache_size=config.cache.max_size,
            cache_ttl=config.cache.ttl_seconds,
            cache_stats_window=config.cache.stats_window,
            rate_limit_per_minute=config.rate_limit.requests_per_minute,
            rate_limit_burst=config.rate_limit.burst_size,
            rate_limit_max_buckets=config.rate_limit.max_buckets,
            rate_limit_idle_ttl_seconds=config.rate_limit.idle_ttl_seconds,
            audit_max_events=config.audit.max_events,
            metrics_sample_window=config.metrics.sample_window,
            max_joins=config.security.max_joins,
            max_nesting_depth=config.security.max_nesting_depth,
            max_in_clause_size=config.security.max_in_clause_size,
            block_recursive_cte=config.security.block_recursive_cte,
            block_cartesian_join=config.security.block_cartesian_join,
        )


class QueryGateMiddleware:
    """
    Middleware for QueryGate request processing.

    Orchestrates validation, caching, rate limiting, metrics, and audit logging.

    Example:
        middleware = QueryGateMiddleware(policy=SecurityPolicy())
        response = middleware.process(
            sql="SELECT * FROM employees",
            user_id="user_123",
        )
    """

    def __init__(
        self,
        policy: SecurityPolicy | None = None,
        config: MiddlewareConfig | None = None,
        metrics: MetricsCollector | None = None,
    ) -> None:
        self._policy = policy or SecurityPolicy()
        self._config = config or MiddlewareConfig()

        self._validator = ASTValidator(
            self._policy,
            max_joins=self._config.max_joins,
            max_nesting_depth=self._config.max_nesting_depth,
            max_in_clause_size=self._config.max_in_clause_size,
            block_recursive_cte=self._config.block_recursive_cte,
            block_cartesian_join=self._config.block_cartesian_join,
        )
        self._cache = (
            ValidationCache(
                max_size=self._config.cache_size,
                ttl_seconds=self._config.cache_ttl,
                stats_window=self._config.cache_stats_window,
            )
            if self._config.enable_cache
            else None
        )
        self._rate_limiter = (
            RateLimiter(
                RateLimitConfig(
                    requests_per_minute=self._config.rate_limit_per_minute,
                    burst_size=self._config.rate_limit_burst,
                    max_buckets=self._config.rate_limit_max_buckets,
                    idle_ttl_seconds=self._config.rate_limit_idle_ttl_seconds,
                )
            )
            if self._config.enable_rate_limit
            else None
        )
        self._metrics = metrics if self._config.enable_metrics else None
        self._audit = (
            AuditLogger(max_events=self._config.audit_max_events)
            if self._config.enable_audit
            else None
        )

    def process(
        self,
        sql: str,
        user_id: str | None = None,
        request_id: str | None = None,
    ) -> QueryResponse:
        """
        Process a SQL query through the middleware pipeline.

        Pipeline:
        1. Generate request ID
        2. Rate limit check
        3. Cache lookup
        4. Validation
        5. Cache store
        6. Metrics
        7. Audit logging

        Args:
            sql: SQL to validate.
            user_id: Optional user identifier.
            request_id: Optional request identifier.

        Returns:
            QueryResponse with validation results.
        """
        start_time = time.monotonic()
        request_id = request_id or str(uuid.uuid4())
        rate_key = user_id or ANONYMOUS_IDENTITY

        # Rate limiting
        if self._rate_limiter:
            if not self._rate_limiter.allow(rate_key):
                duration_ms = (time.monotonic() - start_time) * 1000
                self._record_audit(
                    sql=sql,
                    user_id=user_id,
                    request_id=request_id,
                    decision="rate_limited",
                    duration_ms=duration_ms,
                )
                return QueryResponse(
                    success=False,
                    validation=SQLValidationResult(
                        status=ValidationStatus.FAIL,
                        sql=sql,
                    ),
                    message="Rate limit exceeded. Please try again later.",
                )

        # Cache lookup
        if self._cache:
            cached = self._cache.get(sql)
            if cached is not None:
                if self._metrics:
                    self._metrics.cache_hits.inc()
                duration_ms = (time.monotonic() - start_time) * 1000
                self._record_audit(
                    sql=sql,
                    user_id=user_id,
                    request_id=request_id,
                    decision="cached",
                    duration_ms=duration_ms,
                    validation_result=cached,
                )
                return QueryResponse(
                    success=cached.is_valid,
                    validation=cached,
                    message=None if cached.is_valid else self._get_rejection_message(cached),
                    rejection=self._rejection_explanation(cached),
                )
            if self._metrics:
                self._metrics.cache_misses.inc()

        # Validation
        with track_latency(self._metrics.validation_latency) if self._metrics else NoopContext():
            validation = self._validator.validate(sql)

        # Cache store
        if self._cache and validation.is_valid:
            self._cache.set(sql, validation)

        # Metrics
        if self._metrics:
            self._metrics.requests_total.inc()
            if validation.is_valid:
                self._metrics.allowed_total.inc()
            else:
                self._metrics.rejected_total.inc()
                for violation in validation.violations:
                    self._metrics.track_violation(violation.violation_type.value).inc()
                    self._metrics.policy_violations.inc()

        # Audit logging
        duration_ms = (time.monotonic() - start_time) * 1000
        self._record_audit(
            sql=sql,
            user_id=user_id,
            request_id=request_id,
            decision="allowed" if validation.is_valid else "rejected",
            duration_ms=duration_ms,
            validation_result=validation,
        )

        return QueryResponse(
            success=validation.is_valid,
            validation=validation,
            message=None if validation.is_valid else self._get_rejection_message(validation),
            rejection=self._rejection_explanation(validation),
        )

    def validate_many(
        self,
        queries: list[str],
        user_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Validate multiple SQL queries.

        Args:
            queries: List of SQL queries to validate.
            user_id: Optional user identifier.

        Returns:
            Dictionary with per-query results and summary.
        """
        results = []
        accepted = 0
        rejected = 0

        for sql in queries:
            response = self.process(sql, user_id=user_id)
            results.append(
                {
                    "sql": sql[:200],
                    "valid": response.success,
                    "message": response.message,
                }
            )
            if response.success:
                accepted += 1
            else:
                rejected += 1

        return {
            "results": results,
            "summary": {
                "total": len(queries),
                "accepted": accepted,
                "rejected": rejected,
            },
        }

    def _record_audit(
        self,
        sql: str,
        user_id: str | None,
        request_id: str,
        decision: str,
        duration_ms: float,
        validation_result: SQLValidationResult | None = None,
    ) -> None:
        """Record an audit event."""
        if not self._audit:
            return

        from .cache import normalize_sql

        event = self._audit.create_event(
            sql=sql,
            normalized_sql=normalize_sql(sql),
            decision=decision,
            policy="default",
            duration_ms=duration_ms,
            user_id=user_id,
            request_id=request_id,
            validation_result=validation_result,
        )
        self._audit.log(event)

    def _get_rejection_message(self, validation: SQLValidationResult) -> str:
        """Generate a user-friendly rejection message."""
        if not validation.violations:
            return "Query rejected. Unknown validation error."

        first_violation = validation.violations[0]
        return f"Query rejected.\n\nReason:\n{first_violation.message}"

    def _rejection_explanation(self, validation: SQLValidationResult) -> Any:
        """Build a structured RejectionExplanation when validation failed."""
        from .validator import rejection_explanation_for_result

        return rejection_explanation_for_result(validation)


class NoopContext:
    """No-op context manager for when metrics are disabled."""

    def __enter__(self) -> NoopContext:
        return self

    def __exit__(self, *args: Any) -> None:
        pass
