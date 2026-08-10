"""
QueryGate API Dependencies.

FastAPI dependency injection for QueryGate components.
"""

from __future__ import annotations

import uuid

from ..audit import AuditLogger
from ..cache import ValidationCache
from ..config import QueryGateConfig, load_config
from ..metrics import MetricsCollector, get_metrics
from ..middleware import MiddlewareConfig, QueryGateMiddleware
from ..policies import SecurityPolicy
from ..rate_limit import RateLimitConfig, RateLimiter
from ..readonly import ReadOnlyExecutor
from ..validator import ASTValidator
from .security import ApiKeyAuthenticator

# Global instances
_config: QueryGateConfig | None = None
_middleware: QueryGateMiddleware | None = None
_validator: ASTValidator | None = None
_cache: ValidationCache | None = None
_metrics: MetricsCollector | None = None
_audit: AuditLogger | None = None
_rate_limiter: RateLimiter | None = None
_executor: ReadOnlyExecutor | None = None
_policy: SecurityPolicy | None = None
_authenticator: ApiKeyAuthenticator | None = None


def get_config() -> QueryGateConfig:
    """Get or create global configuration."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def get_policy() -> SecurityPolicy:
    """Get the active policy (mutable store, falls back to config)."""
    global _policy
    if _policy is None:
        _policy = get_config().build_policy()
    return _policy


def set_policy(policy: SecurityPolicy) -> None:
    """Replace the active policy and rebuild policy-dependent components."""
    global _policy, _middleware, _validator, _cache
    _policy = policy
    # Policy changes invalidate cached validation results.
    _middleware = None
    _validator = None
    _cache = None


def get_middleware() -> QueryGateMiddleware:
    """Get or create global middleware."""
    global _middleware
    if _middleware is None:
        config = get_config()
        _middleware = QueryGateMiddleware(
            policy=get_policy(),
            config=MiddlewareConfig.from_querygate_config(config),
            metrics=get_metrics_collector(),
        )
    return _middleware


def get_validator() -> ASTValidator:
    """Get or create global validator."""
    global _validator
    if _validator is None:
        config = get_config()
        _validator = ASTValidator(
            policy=get_policy(),
            max_joins=config.security.max_joins,
            max_nesting_depth=config.security.max_nesting_depth,
            max_in_clause_size=config.security.max_in_clause_size,
            block_recursive_cte=config.security.block_recursive_cte,
            block_cartesian_join=config.security.block_cartesian_join,
        )
    return _validator


def get_cache() -> ValidationCache:
    """Get or create global cache."""
    global _cache
    if _cache is None:
        config = get_config()
        _cache = ValidationCache(
            max_size=config.cache.max_size,
            ttl_seconds=config.cache.ttl_seconds,
            stats_window=config.cache.stats_window,
        )
    return _cache


def get_metrics_collector() -> MetricsCollector:
    """Get or create global metrics collector."""
    global _metrics
    if _metrics is None:
        _metrics = get_metrics()
    return _metrics


def get_audit_logger() -> AuditLogger:
    """Get or create global audit logger."""
    global _audit
    if _audit is None:
        config = get_config()
        _audit = AuditLogger(
            redact_sql=config.audit.redact_sql,
            log_file=config.audit.log_file,
            max_events=config.audit.max_events,
        )
    return _audit


def get_rate_limiter() -> RateLimiter:
    """Get or create global rate limiter."""
    global _rate_limiter
    if _rate_limiter is None:
        config = get_config()
        _rate_limiter = RateLimiter(
            RateLimitConfig(
                requests_per_minute=config.rate_limit.requests_per_minute,
                burst_size=config.rate_limit.burst_size,
                window_seconds=config.rate_limit.window_seconds,
                max_buckets=config.rate_limit.max_buckets,
                idle_ttl_seconds=config.rate_limit.idle_ttl_seconds,
            )
        )
    return _rate_limiter


def get_executor() -> ReadOnlyExecutor:
    """Get or create the shared read-only executor."""
    global _executor
    if _executor is None:
        _executor = ReadOnlyExecutor(get_config().database.to_executor_config())
    return _executor


def get_authenticator() -> ApiKeyAuthenticator:
    """Get or create the global API key authenticator."""
    global _authenticator
    if _authenticator is None:
        config = get_config()
        _authenticator = ApiKeyAuthenticator(
            api_key=config.auth.api_key,
            admin_api_key=config.auth.admin_api_key,
        )
    return _authenticator


def configure_auth(api_key: str | None = None, admin_api_key: str | None = None) -> None:
    """Configure the authenticator (called by create_app with explicit values)."""
    global _authenticator
    config = get_config()
    _authenticator = ApiKeyAuthenticator(
        api_key=api_key if api_key is not None else config.auth.api_key,
        admin_api_key=admin_api_key if admin_api_key is not None else config.auth.admin_api_key,
    )


async def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())


def reset_globals() -> None:
    """Reset all global instances (for testing)."""
    global _config, _middleware, _validator, _cache, _metrics
    global _audit, _rate_limiter, _executor, _policy, _authenticator
    _config = None
    _middleware = None
    _validator = None
    _cache = None
    _metrics = None
    _audit = None
    _rate_limiter = None
    _executor = None
    _policy = None
    _authenticator = None
