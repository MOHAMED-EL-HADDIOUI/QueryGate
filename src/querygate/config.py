"""
QueryGate Configuration Layer.

Centralizes configuration with support for environment variables,
.env files, and constructor overrides.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .policies import SecurityPolicy


def _env(key: str, default: Any = None, cast: type = str) -> Any:
    """Read environment variable with optional type casting."""
    value = os.environ.get(key, default)
    if value is None:
        return default
    if cast is bool:
        return str(value).lower() in ("true", "1", "yes", "on")
    if cast is int:
        return int(value)
    if cast is float:
        return float(value)
    return cast(value)


@dataclass
class CacheConfig:
    """Configuration for validation cache."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_ENABLE_CACHE", True, bool))
    max_size: int = field(default_factory=lambda: _env("QUERYGATE_CACHE_SIZE", 1024, int))
    ttl_seconds: float = field(default_factory=lambda: _env("QUERYGATE_CACHE_TTL", 300.0, float))


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_RATE_LIMIT_ENABLED", True, bool))
    requests_per_minute: int = field(
        default_factory=lambda: _env("QUERYGATE_RATE_LIMIT", 100, int)
    )
    burst_size: int = field(default_factory=lambda: _env("QUERYGATE_RATE_BURST", 20, int))
    window_seconds: int = field(default_factory=lambda: _env("QUERYGATE_RATE_WINDOW", 60, int))


@dataclass
class TelemetryConfig:
    """Configuration for telemetry and observability."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_ENABLE_TELEMETRY", False, bool))
    otlp_endpoint: str = field(
        default_factory=lambda: _env("QUERYGATE_OTLP_ENDPOINT", "http://localhost:4317")
    )
    service_name: str = field(
        default_factory=lambda: _env("QUERYGATE_SERVICE_NAME", "querygate")
    )


@dataclass
class MetricsConfig:
    """Configuration for Prometheus metrics."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_ENABLE_METRICS", True, bool))
    prefix: str = field(default_factory=lambda: _env("QUERYGATE_METRICS_PREFIX", "querygate"))


@dataclass
class AuditConfig:
    """Configuration for audit logging."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_ENABLE_AUDIT", True, bool))
    log_file: str | None = field(
        default_factory=lambda: _env("QUERYGATE_AUDIT_LOG_FILE", None)
    )
    redact_sql: bool = field(default_factory=lambda: _env("QUERYGATE_REDACT_SQL", False, bool))


@dataclass
class SecurityConfig:
    """Configuration for security enhancements."""

    max_complexity: str = field(
        default_factory=lambda: _env("QUERYGATE_MAX_COMPLEXITY", "HIGH")
    )
    max_joins: int = field(default_factory=lambda: _env("QUERYGATE_MAX_JOINS", 10, int))
    max_nesting_depth: int = field(
        default_factory=lambda: _env("QUERYGATE_MAX_NESTING_DEPTH", 5, int)
    )
    max_in_clause_size: int = field(
        default_factory=lambda: _env("QUERYGATE_MAX_IN_CLAUSE", 1000, int)
    )
    block_recursive_cte: bool = field(
        default_factory=lambda: _env("QUERYGATE_BLOCK_RECURSIVE_CTE", True, bool)
    )
    block_cartesian_join: bool = field(
        default_factory=lambda: _env("QUERYGATE_BLOCK_CARTESIAN_JOIN", True, bool)
    )


@dataclass
class DatabaseConfig:
    """Configuration for database connection."""

    dialect: str = field(default_factory=lambda: _env("QUERYGATE_DIALECT", "postgres"))
    host: str = field(default_factory=lambda: _env("QUERYGATE_DB_HOST", "localhost"))
    port: int = field(default_factory=lambda: _env("QUERYGATE_DB_PORT", 5432, int))
    database: str = field(default_factory=lambda: _env("QUERYGATE_DB_NAME", "postgres"))
    user: str = field(default_factory=lambda: _env("QUERYGATE_DB_USER", "querygate_reader"))
    password: str = field(default_factory=lambda: _env("QUERYGATE_DB_PASSWORD", ""))
    connect_timeout: int = field(default_factory=lambda: _env("QUERYGATE_DB_TIMEOUT", 10, int))


@dataclass
class QueryGateConfig:
    """
    Main configuration class for QueryGate.

    Aggregates all sub-configurations and provides a single entry point.
    Configuration priority: constructor > environment variables > defaults.
    """

    cache: CacheConfig = field(default_factory=CacheConfig)
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)
    telemetry: TelemetryConfig = field(default_factory=TelemetryConfig)
    metrics: MetricsConfig = field(default_factory=MetricsConfig)
    audit: AuditConfig = field(default_factory=AuditConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)

    # Policy overrides from environment
    allowed_tables: list[str] = field(
        default_factory=lambda: _env_list("QUERYGATE_ALLOWED_TABLES", [])
    )
    blocked_tables: list[str] = field(
        default_factory=lambda: _env_list("QUERYGATE_BLOCKED_TABLES", [])
    )
    allowed_schemas: list[str] = field(
        default_factory=lambda: _env_list("QUERYGATE_ALLOWED_SCHEMAS", ["public", "analytics"])
    )
    blocked_schemas: list[str] = field(
        default_factory=lambda: _env_list(
            "QUERYGATE_BLOCKED_SCHEMAS", ["pg_catalog", "information_schema"]
        )
    )

    def build_policy(self) -> SecurityPolicy:
        """Build a SecurityPolicy from this configuration."""
        return SecurityPolicy(
            allowed_tables=self.allowed_tables if self.allowed_tables else [],
            blocked_tables=self.blocked_tables if self.blocked_tables else [],
            allowed_schemas=self.allowed_schemas if self.allowed_schemas else [],
            blocked_schemas=self.blocked_schemas if self.blocked_schemas else [],
        )


def _env_list(key: str, default: list[str]) -> list[str]:
    """Read a comma-separated list from environment variable."""
    value = os.environ.get(key)
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


def load_config(**overrides: Any) -> QueryGateConfig:
    """
    Load configuration with overrides.

    Args:
        **overrides: Keyword arguments to override defaults.

    Returns:
        QueryGateConfig instance.
    """
    config = QueryGateConfig()

    for key, value in overrides.items():
        if hasattr(config, key):
            setattr(config, key, value)

    return config
