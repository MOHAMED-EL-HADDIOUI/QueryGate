"""
QueryGate LlamaIndex Integration.

Provides a safe SQL retriever for LlamaIndex workflows.
"""

from __future__ import annotations

from typing import Any

from ..validator import ASTValidator
from ..policies import SecurityPolicy


class SafeSQLRetriever:
    """
    LlamaIndex-compatible SQL retriever with QueryGate validation.

    Transparently validates generated SQL before execution.

    Example:
        retriever = SafeSQLRetriever(connection_string="postgresql://...")
        result = retriever.retrieve("SELECT * FROM employees")
    """

    def __init__(
        self,
        connection_string: str | None = None,
        policy: SecurityPolicy | None = None,
    ) -> None:
        self._connection_string = connection_string
        self._validator = ASTValidator(policy or SecurityPolicy())

    def retrieve(self, sql: str) -> dict[str, Any]:
        """
        Validate and execute SQL query.

        Args:
            sql: SQL query to execute.

        Returns:
            Dictionary with results or error.
        """
        # Validate
        result = self._validator.validate(sql)

        if not result.is_valid:
            first_violation = result.violations[0] if result.violations else None
            return {
                "success": False,
                "error": first_violation.message if first_violation else "Validation failed",
                "sql": sql[:200],
            }

        # Execute if connection string provided
        if self._connection_string:
            try:
                from ..readonly import ReadOnlyExecutor

                executor = ReadOnlyExecutor()
                exec_result = executor.execute(sql)

                return {
                    "success": exec_result.success,
                    "columns": exec_result.columns,
                    "rows": exec_result.rows,
                    "row_count": exec_result.row_count,
                }
            except Exception as e:
                return {
                    "success": False,
                    "error": str(e),
                }

        return {
            "success": True,
            "sql": sql[:200],
            "statement_type": result.statement_type,
        }

    def query(self, sql: str) -> Any:
        """
        Query interface for LlamaIndex compatibility.

        Args:
            sql: SQL query.

        Returns:
            Query results.
        """
        return self.retrieve(sql)
