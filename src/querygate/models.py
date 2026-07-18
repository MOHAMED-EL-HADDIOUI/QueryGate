"""
QueryGate Pydantic Models.

Defines data models for validation results, execution results, and API contracts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ValidationStatus(str, Enum):
    """Status of SQL validation."""

    PASS = "pass"
    FAIL = "fail"


class ViolationType(str, Enum):
    """Types of security violations."""

    STATEMENT_DENIED = "statement_denied"
    TABLE_DENIED = "table_denied"
    SCHEMA_DENIED = "schema_denied"
    FUNCTION_DENIED = "function_denied"
    MULTIPLE_STATEMENTS = "multiple_statements"
    INJECTION_DETECTED = "injection_detected"
    PARSE_ERROR = "parse_error"
    POLICY_VIOLATION = "policy_violation"


class SecurityViolation(BaseModel):
    """Details of a security policy violation."""

    violation_type: ViolationType
    message: str
    details: dict[str, Any] = Field(default_factory=dict)

    class Config:
        frozen = True


class SQLValidationResult(BaseModel):
    """Result of SQL AST validation."""

    status: ValidationStatus
    sql: str
    statement_type: str | None = None
    violations: list[SecurityViolation] = Field(default_factory=list)
    validated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def is_valid(self) -> bool:
        return self.status == ValidationStatus.PASS


class ExecutionResult(BaseModel):
    """Result of SQL query execution."""

    success: bool
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    execution_time_ms: float = 0.0
    error: str | None = None


class QueryRequest(BaseModel):
    """Request model for query execution."""

    sql: str = Field(..., min_length=1, max_length=10000)
    user_id: str | None = None
    timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)


class QueryResponse(BaseModel):
    """Response model for query results."""

    success: bool
    validation: SQLValidationResult
    execution: ExecutionResult | None = None
    message: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RejectionLog(BaseModel):
    """Log entry for rejected queries."""

    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    user_id: str | None = None
    generated_sql: str
    reason: str
    policy_violated: str
    execution_blocked: bool = True
