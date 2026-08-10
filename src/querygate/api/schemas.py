"""
QueryGate API Schemas.

Pydantic models for API request/response validation.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class ValidateRequest(BaseModel):
    """Request model for SQL validation."""

    sql: str = Field(..., min_length=1, max_length=10000, description="SQL to validate")
    user_id: str | None = Field(None, description="Optional user identifier")
    execute: bool = Field(False, description="Execute if validation passes")


class ExecuteRequest(BaseModel):
    """Request model for SQL execution."""

    sql: str = Field(..., min_length=1, max_length=10000, description="SQL to execute")
    user_id: str | None = Field(None, description="Optional user identifier")
    timeout_seconds: float = Field(30.0, ge=1.0, le=300.0, description="Query timeout")


class ValidateManyRequest(BaseModel):
    """Request model for batch validation."""

    queries: list[str] = Field(..., min_length=1, max_length=100, description="SQL queries to validate")
    user_id: str | None = Field(None, description="Optional user identifier")


class ViolationResponse(BaseModel):
    """Response model for a security violation."""

    violation_type: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationResponse(BaseModel):
    """Response model for SQL validation."""

    valid: bool
    sql: str
    statement_type: str | None = None
    message: str | None = None
    violations: list[ViolationResponse] = Field(default_factory=list)
    duration_ms: float = 0.0


class ExecutionResponse(BaseModel):
    """Response model for SQL execution."""

    success: bool
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    execution_time_ms: float = 0.0
    error: str | None = None
    error_code: str | None = None
    truncated: bool = False
    max_rows: int | None = None


class ValidateResponse(BaseModel):
    """Response model for validate endpoint."""

    valid: bool
    sql: str
    statement_type: str | None = None
    violations: list[ViolationResponse] = Field(default_factory=list)
    execution: ExecutionResponse | None = None
    message: str | None = None
    rejection: dict[str, Any] | None = None
    duration_ms: float = 0.0


class ValidateManyResponse(BaseModel):
    """Response model for batch validation."""

    results: list[ValidationResponse]
    summary: dict[str, int]


class HealthResponse(BaseModel):
    """Response model for health check."""

    status: str = "healthy"
    version: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class VersionResponse(BaseModel):
    """Response model for version endpoint."""

    version: str
    python_version: str
    sqlglot_version: str
    features: list[str]


class MetricsResponse(BaseModel):
    """Response model for metrics endpoint."""

    metrics: dict[str, Any]


class PolicyResponse(BaseModel):
    """Response model for policy endpoint."""

    allowed_tables: list[str]
    blocked_tables: list[str]
    allowed_schemas: list[str]
    blocked_schemas: list[str]
    blocked_functions: list[str]
    allow_updates: bool
    allow_inserts: bool
    allow_deletes: bool
    allow_multiple_statements: bool


class UpdatePolicyRequest(BaseModel):
    """Request model for updating policy."""

    allowed_tables: list[str] | None = None
    blocked_tables: list[str] | None = None
    allowed_schemas: list[str] | None = None
    blocked_schemas: list[str] | None = None
    blocked_functions: list[str] | None = None
    allow_updates: bool | None = None
    allow_inserts: bool | None = None
    allow_deletes: bool | None = None
    allow_multiple_statements: bool | None = None


class ErrorResponse(BaseModel):
    """Response model for errors."""

    error: str
    detail: str | None = None
    request_id: str | None = None
