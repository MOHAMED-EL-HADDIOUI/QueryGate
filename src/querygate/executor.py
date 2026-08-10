"""
QueryGate Executor Orchestrates validation and execution.

This module ties together the parser, validator, and executor
into a complete validation pipeline.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .exceptions import QueryGateError
from .models import (
    ExecutionResult,
    QueryResponse,
    RejectionLog,
)
from .policies import SecurityPolicy
from .readonly import ReadOnlyExecutor
from .validator import ASTValidator, rejection_explanation_for_result

if TYPE_CHECKING:
    from .middleware import QueryGateMiddleware

logger = logging.getLogger("querygate.executor")


class QueryGate:
    """
    Main QueryGate interface that orchestrates SQL validation and execution.

    This class sits between the LLM and the database, ensuring that only
    safe, validated SQL queries are executed.

    When a ``middleware`` is provided, validation (including caching, rate
    limiting, metrics and audit logging) is delegated to it, keeping a single
    canonical validation pipeline across the library and the API.

    Example:
        gate = QueryGate(policy, executor)
        response = gate.execute_query("SELECT * FROM employees")
        if response.success:
            print(response.execution.rows)
    """

    def __init__(
        self,
        policy: SecurityPolicy | None = None,
        executor: ReadOnlyExecutor | None = None,
        middleware: QueryGateMiddleware | None = None,
    ) -> None:
        self.policy = policy or SecurityPolicy()
        self.validator = ASTValidator(self.policy)
        self.executor = executor or ReadOnlyExecutor()
        self.middleware = middleware

    def _validate(self, sql: str, user_id: str | None = None) -> QueryResponse:
        """Validate SQL through the middleware pipeline when present."""
        if self.middleware is not None:
            return self.middleware.process(sql, user_id=user_id)
        validation = self.validator.validate(sql)
        return QueryResponse(
            success=validation.is_valid,
            validation=validation,
            message=None if validation.is_valid else self._get_rejection_message(validation),
            rejection=rejection_explanation_for_result(validation),
        )

    def execute_query(self, sql: str, user_id: str | None = None) -> QueryResponse:
        """
        Validate and execute a SQL query.

        This is the main entry point for the QueryGate pipeline.

        Args:
            sql: The SQL to validate and execute.
            user_id: Optional user identifier for logging.

        Returns:
            QueryResponse with validation and execution results.
        """
        # Step 1: Validate the SQL
        response = self._validate(sql, user_id)

        if not response.success:
            # Log rejection
            self._log_rejection(sql, user_id, response.validation.violations)
            return response

        validation = response.validation

        # Step 2: Execute the validated SQL
        try:
            execution = self.executor.execute(sql)
        except QueryGateError as e:
            execution = ExecutionResult(success=False, error=str(e))

        return QueryResponse(
            success=execution.success,
            validation=validation,
            execution=execution,
            message=None if execution.success else execution.error,
        )

    def validate_only(self, sql: str, user_id: str | None = None) -> QueryResponse:
        """
        Validate SQL without executing.

        Useful for testing and dry-run scenarios.

        Args:
            sql: The SQL to validate.
            user_id: Optional user identifier for logging.

        Returns:
            QueryResponse with validation results only.
        """
        return self._validate(sql, user_id)

    def _log_rejection(
        self,
        sql: str,
        user_id: str | None,
        violations: list,
    ) -> None:
        """Log a rejected query."""
        for violation in violations:
            log_entry = RejectionLog(
                user_id=user_id,
                generated_sql=sql,
                reason=violation.message,
                policy_violated=violation.violation_type.value,
            )
            logger.warning(
                "Query rejected: %s | User: %s | SQL: %s",
                log_entry.reason,
                log_entry.user_id or "anonymous",
                sql[:100],
            )

    def _get_rejection_message(self, validation: Any) -> str:
        """Generate a user-friendly rejection message."""
        if not validation.violations:
            return "Query rejected. Unknown validation error."

        first_violation = validation.violations[0]
        return f"Query rejected.\n\nReason:\n{first_violation.message}"
