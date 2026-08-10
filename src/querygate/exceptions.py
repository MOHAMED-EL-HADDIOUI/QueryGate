"""
QueryGate Exception Hierarchy.

Provides structured exceptions for SQL validation and execution failures.
Never exposes internal parser errors to clients.
"""

from __future__ import annotations


class QueryGateError(Exception):
    """Base exception for all QueryGate errors."""

    def __init__(self, message: str, *, reason: str | None = None) -> None:
        self.reason = reason or message
        super().__init__(message)


class SQLParseError(QueryGateError):
    """Raised when SQL cannot be parsed into a valid AST."""

    def __init__(self, message: str = "Failed to parse SQL statement.") -> None:
        super().__init__(message, reason="Malformed SQL: could not parse statement.")


class ValidationError(QueryGateError):
    """Raised when AST validation fails against security policy."""

    def __init__(self, message: str, *, reason: str | None = None) -> None:
        super().__init__(message, reason=reason)


class StatementDeniedError(ValidationError):
    """Raised when a statement type is not allowed."""

    def __init__(self, statement_type: str) -> None:
        message = f"Only SELECT queries are permitted. Got: {statement_type}"
        super().__init__(message, reason="Only SELECT queries are permitted.")


class TableAccessDeniedError(ValidationError):
    """Raised when access to a specific table is forbidden."""

    def __init__(self, table_name: str) -> None:
        message = f"Access to table '{table_name}' is forbidden."
        super().__init__(message, reason=message)


class SchemaAccessDeniedError(ValidationError):
    """Raised when access to a specific schema is forbidden."""

    def __init__(self, schema_name: str) -> None:
        message = f"Access to schema '{schema_name}' is forbidden."
        super().__init__(message, reason=message)


class FunctionDeniedError(ValidationError):
    """Raised when a blocked function is detected."""

    def __init__(self, function_name: str) -> None:
        message = f"Function {function_name}() is not allowed."
        super().__init__(message, reason=message)


class MultipleStatementError(ValidationError):
    """Raised when multiple statements are detected."""

    def __init__(self) -> None:
        message = "Multiple statements are not allowed. Only one statement per query."
        super().__init__(message, reason="Only one statement per query.")


class InjectionDetectedError(ValidationError):
    """Raised when potential SQL injection is detected."""

    def __init__(self) -> None:
        message = "Potential SQL injection detected."
        super().__init__(message, reason="Potential SQL injection detected.")


class ExecutionError(QueryGateError):
    """Raised when query execution fails."""

    def __init__(self, message: str = "Query execution failed.") -> None:
        super().__init__(message, reason="Query execution failed.")


class QueryTimeoutError(QueryGateError):
    """Raised when query execution exceeds the configured timeout."""

    def __init__(self, timeout_seconds: float) -> None:
        message = f"Query timed out after {timeout_seconds:.1f} seconds."
        super().__init__(message, reason="Query execution timed out.")


class ConnectionError(QueryGateError):
    """Raised when database connection fails."""

    def __init__(self, message: str = "Failed to connect to database.") -> None:
        super().__init__(message, reason="Database connection failed.")
