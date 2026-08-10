"""
QueryGate — Safe Text-to-SQL Guardrails.

A production-grade security layer for LLM-generated SQL queries.
Validates SQL using AST inspection and enforces read-only database access.
"""

from .audit import AuditEvent, AuditLogger
from .cache import ValidationCache, normalize_sql, sql_hash
from .compatibility import DatabaseAdapter, get_adapter, get_supported_dialects

# Phase 2 - Production Hardening
from .config import QueryGateConfig, load_config
from .exceptions import (
    ConnectionError,
    ExecutionError,
    FunctionDeniedError,
    InjectionDetectedError,
    MultipleStatementError,
    QueryGateError,
    SchemaAccessDeniedError,
    SQLParseError,
    StatementDeniedError,
    TableAccessDeniedError,
    ValidationError,
)
from .executor import QueryGate, ReadOnlyExecutor
from .explain import ComplexityAnalyzer, ComplexityLevel, explain_query
from .metrics import MetricsCollector, get_metrics, track_latency
from .middleware import QueryGateMiddleware
from .models import (
    ExecutionResult,
    QueryRequest,
    QueryResponse,
    RejectionLog,
    SecurityViolation,
    SQLValidationResult,
    ValidationStatus,
    ViolationType,
)
from .parser import (
    extract_functions,
    extract_schemas,
    extract_tables,
    parse_sql,
    parse_sql_safe,
)
from .policies import SecurityPolicy, get_default_policy, get_restrictive_policy
from .rate_limit import RateLimitConfig, RateLimiter
from .readonly import DatabaseConfig
from .telemetry import TelemetryProvider, is_telemetry_available
from .validator import ASTValidator, validate_sql

__all__ = [
    # Main interface
    "QueryGate",
    "ReadOnlyExecutor",
    "DatabaseConfig",
    "ASTValidator",
    "validate_sql",
    # Models
    "SQLValidationResult",
    "ExecutionResult",
    "SecurityViolation",
    "QueryRequest",
    "QueryResponse",
    "RejectionLog",
    "ValidationStatus",
    "ViolationType",
    # Policies
    "SecurityPolicy",
    "get_default_policy",
    "get_restrictive_policy",
    # Parser
    "parse_sql",
    "parse_sql_safe",
    "extract_tables",
    "extract_schemas",
    "extract_functions",
    # Exceptions
    "QueryGateError",
    "SQLParseError",
    "ValidationError",
    "StatementDeniedError",
    "TableAccessDeniedError",
    "SchemaAccessDeniedError",
    "FunctionDeniedError",
    "MultipleStatementError",
    "InjectionDetectedError",
    "ExecutionError",
    "ConnectionError",
    # Phase 2 - Configuration
    "QueryGateConfig",
    "load_config",
    # Phase 2 - Cache
    "ValidationCache",
    "normalize_sql",
    "sql_hash",
    # Phase 2 - Metrics
    "MetricsCollector",
    "get_metrics",
    "track_latency",
    # Phase 2 - Audit
    "AuditLogger",
    "AuditEvent",
    # Phase 2 - Rate Limiting
    "RateLimiter",
    "RateLimitConfig",
    # Phase 2 - Middleware
    "QueryGateMiddleware",
    # Phase 2 - EXPLAIN & Complexity
    "ComplexityAnalyzer",
    "ComplexityLevel",
    "explain_query",
    # Phase 2 - Compatibility
    "get_adapter",
    "get_supported_dialects",
    "DatabaseAdapter",
    # Phase 2 - Telemetry
    "TelemetryProvider",
    "is_telemetry_available",
]

__version__ = "1.0.0"
