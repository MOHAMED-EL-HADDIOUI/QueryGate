"""
QueryGate LangChain Integration.

Provides a SQL tool for LangChain agents.
"""

from __future__ import annotations

from typing import Any

from ..validator import ASTValidator
from ..policies import SecurityPolicy
from ..models import SQLValidationResult, ValidationStatus


class QueryGateSQLTool:
    """
    LangChain-compatible SQL tool with QueryGate validation.

    Automatically validates SQL before execution and returns
    structured results with rejection reasons.

    Example:
        tool = QueryGateSQLTool(policy=SecurityPolicy())
        result = tool.run("SELECT * FROM employees")
    """

    name: str = "querygate_sql"
    description: str = (
        "Validates and executes SQL queries safely. "
        "Only SELECT queries are allowed. "
        "Returns structured results with validation status."
    )

    def __init__(
        self,
        policy: SecurityPolicy | None = None,
        connection_string: str | None = None,
    ) -> None:
        self._validator = ASTValidator(policy or SecurityPolicy())
        self._connection_string = connection_string

    def run(self, sql: str, **kwargs: Any) -> str:
        """
        Validate and optionally execute SQL.

        Args:
            sql: SQL to validate/execute.
            **kwargs: Additional arguments.

        Returns:
            JSON string with results.
        """
        import json

        # Validate
        result = self._validator.validate(sql)

        if not result.is_valid:
            first_violation = result.violations[0] if result.violations else None
            return json.dumps({
                "status": "rejected",
                "sql": sql[:200],
                "error": first_violation.message if first_violation else "Validation failed",
                "violations": [
                    {
                        "type": v.violation_type.value,
                        "message": v.message,
                    }
                    for v in result.violations
                ],
            })

        # Execute if connection string provided
        if self._connection_string:
            try:
                from ..readonly import ReadOnlyExecutor, DatabaseConfig

                executor = ReadOnlyExecutor()
                exec_result = executor.execute(sql)

                return json.dumps({
                    "status": "success",
                    "columns": exec_result.columns,
                    "rows": exec_result.rows[:100],  # Limit rows
                    "row_count": exec_result.row_count,
                })
            except Exception as e:
                return json.dumps({
                    "status": "error",
                    "error": str(e),
                })

        return json.dumps({
            "status": "valid",
            "sql": sql[:200],
            "statement_type": result.statement_type,
        })

    def _run(self, sql: str, **kwargs: Any) -> str:
        """LangChain compatibility method."""
        return self.run(sql, **kwargs)

    async def _arun(self, sql: str, **kwargs: Any) -> str:
        """Async version of _run."""
        return self.run(sql, **kwargs)
