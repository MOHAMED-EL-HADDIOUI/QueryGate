"""
QueryGate API Dependencies.

FastAPI dependency injection for QueryGate components.
"""

from __future__ import annotations

import uuid
from typing import AsyncGenerator

from ..config import QueryGateConfig, load_config
from ..middleware import QueryGateMiddleware
from ..policies import SecurityPolicy
from ..validator import ASTValidator
from ..cache import ValidationCache
from ..metrics import MetricsCollector, get_metrics
from ..audit import AuditLogger
from ..rate_limit import RateLimiter

# Global instances
_config: QueryGateConfig | None = None
_middleware: QueryGateMiddleware | None = None
_validator: ASTValidator | None = None
_cache: ValidationCache | None = None
_metrics: MetricsCollector | None = None
_audit: AuditLogger | None = None
_rate_limiter: RateLimiter | None = None


def get_config() -> QueryGateConfig:
    """Get or create global configuration."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def get_middleware() -> QueryGateMiddleware:
    """Get or create global middleware."""
    global _middleware
    if _middleware is None:
        config = get_config()
        policy = config.build_policy()
        _middleware = QueryGateMiddleware(policy=policy)
    return _middleware


def get_validator() -> ASTValidator:
    """Get or create global validator."""
    global _validator
    if _validator is None:
        config = get_config()
        policy = config.build_policy()
        _validator = ASTValidator(policy=policy)
    return _validator


def get_cache() -> ValidationCache:
    """Get or create global cache."""
    global _cache
    if _cache is None:
        config = get_config()
        _cache = ValidationCache(
            max_size=config.cache.max_size,
            ttl_seconds=config.cache.ttl_seconds,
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
        _audit = AuditLogger(redact_sql=config.audit.redact_sql)
    return _audit


def get_rate_limiter() -> RateLimiter:
    """Get or create global rate limiter."""
    global _rate_limiter
    if _rate_limiter is None:
        config = get_config()
        _rate_limiter = RateLimiter(
            requests_per_minute=config.rate_limit.requests_per_minute
        )
    return _rate_limiter


async def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())


def reset_globals() -> None:
    """Reset all global instances (for testing)."""
    global _config, _middleware, _validator, _cache, _metrics, _audit, _rate_limiter
    _config = None
    _middleware = None
    _validator = None
    _cache = None
    _metrics = None
    _audit = None
    _rate_limiter = None
