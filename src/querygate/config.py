"""
QueryGate Configuration Layer.

Centralizes configuration with support for environment variables,
.env files, and constructor overrides.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .policies import SecurityPolicy

if TYPE_CHECKING:
    from .readonly import DatabaseConfig as ExecutorDatabaseConfig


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


def _env_list(key: str, default: list[str]) -> list[str]:
    """Read a comma-separated list from environment variable."""
    value = os.environ.get(key)
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass
class CacheConfig:
    """Configuration for validation cache."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_ENABLE_CACHE", True, bool))
    max_size: int = field(default_factory=lambda: _env("QUERYGATE_CACHE_SIZE", 1024, int))
    ttl_seconds: float = field(default_factory=lambda: _env("QUERYGATE_CACHE_TTL", 300.0, float))
    stats_window: int = field(
        default_factory=lambda: _env("QUERYGATE_CACHE_STATS_WINDOW", 1000, int)
    )


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_RATE_LIMIT_ENABLED", True, bool))
    requests_per_minute: int = field(
        default_factory=lambda: _env("QUERYGATE_RATE_LIMIT", 100, int)
    )
    burst_size: int = field(default_factory=lambda: _env("QUERYGATE_RATE_BURST", 20, int))
    window_seconds: int = field(default_factory=lambda: _env("QUERYGATE_RATE_WINDOW", 60, int))
    max_buckets: int = field(
        default_factory=lambda: _env("QUERYGATE_RATE_MAX_BUCKETS", 10000, int)
    )
    idle_ttl_seconds: int = field(
        default_factory=lambda: _env("QUERYGATE_RATE_IDLE_TTL", 600, int)
    )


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
    sample_window: int = field(
        default_factory=lambda: _env("QUERYGATE_METRICS_SAMPLE_WINDOW", 1000, int)
    )


@dataclass
class AuditConfig:
    """Configuration for audit logging."""

    enabled: bool = field(default_factory=lambda: _env("QUERYGATE_ENABLE_AUDIT", True, bool))
    log_file: str | None = field(
        default_factory=lambda: _env("QUERYGATE_AUDIT_LOG_FILE", None)
    )
    redact_sql: bool = field(default_factory=lambda: _env("QUERYGATE_REDACT_SQL", False, bool))
    max_events: int = field(
        default_factory=lambda: _env("QUERYGATE_AUDIT_MAX_EVENTS", 10000, int)
    )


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
class AuthConfig:
    """Configuration for API authentication."""

    api_key: str | None = field(
        default_factory=lambda: _env("QUERYGATE_API_KEY", None),
        repr=False,
    )
    admin_api_key: str | None = field(
        default_factory=lambda: _env("QUERYGATE_ADMIN_API_KEY", None),
        repr=False,
    )


@dataclass
class DatabaseConfig:
    """Configuration for database connection."""

    dialect: str = field(default_factory=lambda: _env("QUERYGATE_DIALECT", "postgres"))
    host: str = field(default_factory=lambda: _env("QUERYGATE_DB_HOST", "localhost"))
    port: int = field(default_factory=lambda: _env("QUERYGATE_DB_PORT", 5432, int))
    database: str = field(default_factory=lambda: _env("QUERYGATE_DB_NAME", "postgres"))
    user: str = field(default_factory=lambda: _env("QUERYGATE_DB_USER", "querygate_reader"))
    password: str = field(
        default_factory=lambda: _env("QUERYGATE_DB_PASSWORD", ""),
        repr=False,
    )
    connect_timeout: int = field(default_factory=lambda: _env("QUERYGATE_DB_TIMEOUT", 10, int))
    query_timeout_seconds: float = field(
        default_factory=lambda: _env("QUERYGATE_EXECUTION_TIMEOUT", 30.0, float)
    )
    max_rows: int = field(default_factory=lambda: _env("QUERYGATE_MAX_ROWS", 1000, int))

    def to_executor_config(self) -> ExecutorDatabaseConfig:
        """Convert to the executor's database configuration."""
        from .readonly import DatabaseConfig as ExecutorDatabaseConfig

        return ExecutorDatabaseConfig(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            password=self.password,
            connect_timeout=self.connect_timeout,
            query_timeout_seconds=self.query_timeout_seconds,
            max_rows=self.max_rows,
        )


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
    auth: AuthConfig = field(default_factory=AuthConfig)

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

    # HTTP surface configuration
    cors_origins: list[str] = field(
        default_factory=lambda: _env_list("QUERYGATE_CORS_ORIGINS", [])
    )

    def build_policy(self) -> SecurityPolicy:
        """Build a SecurityPolicy from this configuration."""
        return SecurityPolicy(
            allowed_tables=self.allowed_tables if self.allowed_tables else [],
            blocked_tables=self.blocked_tables if self.blocked_tables else [],
            allowed_schemas=self.allowed_schemas if self.allowed_schemas else [],
            blocked_schemas=self.blocked_schemas if self.blocked_schemas else [],
        )

    def validate(self) -> None:
        """Validate configuration, raising ValueError on invalid values."""
        if self.rate_limit.requests_per_minute <= 0:
            raise ValueError("QUERYGATE_RATE_LIMIT must be a positive integer")
        if self.rate_limit.burst_size <= 0:
            raise ValueError("QUERYGATE_RATE_BURST must be a positive integer")
        if self.rate_limit.max_buckets <= 0:
            raise ValueError("QUERYGATE_RATE_MAX_BUCKETS must be a positive integer")
        if self.rate_limit.idle_ttl_seconds <= 0:
            raise ValueError("QUERYGATE_RATE_IDLE_TTL must be a positive integer")
        if self.cache.max_size <= 0:
            raise ValueError("QUERYGATE_CACHE_SIZE must be a positive integer")
        if self.cache.ttl_seconds <= 0:
            raise ValueError("QUERYGATE_CACHE_TTL must be a positive number")
        if self.audit.max_events <= 0:
            raise ValueError("QUERYGATE_AUDIT_MAX_EVENTS must be a positive integer")
        if self.metrics.sample_window <= 0:
            raise ValueError("QUERYGATE_METRICS_SAMPLE_WINDOW must be a positive integer")
        if self.database.query_timeout_seconds <= 0 or self.database.query_timeout_seconds > 86400:
            raise ValueError(
                "QUERYGATE_EXECUTION_TIMEOUT must be between 0 (exclusive) and 86400 seconds"
            )
        if self.database.max_rows <= 0:
            raise ValueError("QUERYGATE_MAX_ROWS must be a positive integer")
        if self.database.port <= 0 or self.database.port > 65535:
            raise ValueError("QUERYGATE_DB_PORT must be a valid TCP port")
        for origin in self.cors_origins:
            if origin == "*":
                raise ValueError(
                    "Wildcard CORS origin '*' is not allowed; configure explicit origins "
                    "via QUERYGATE_CORS_ORIGINS"
                )
            if not (origin.startswith("http://") or origin.startswith("https://")):
                raise ValueError(
                    f"Invalid CORS origin '{origin}'; origins must be absolute URLs"
                )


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

    config.validate()
    return config
