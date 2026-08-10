"""
QueryGate OpenAI Integration.

Provides helper functions for OpenAI SQL generation with validation.
"""

from __future__ import annotations

from typing import Any

from ..policies import SecurityPolicy
from ..prompts import SYSTEM_PROMPT
from ..validator import ASTValidator


class OpenAISQLHelper:
    """
    Helper for OpenAI SQL generation with QueryGate validation.

    Provides system prompts and validation for safe SQL generation.

    Example:
        helper = OpenAISQLHelper()
        messages = helper.create_messages("Show me all employees")
        # Use with OpenAI API
    """

    def __init__(self, policy: SecurityPolicy | None = None) -> None:
        self._validator = ASTValidator(policy or SecurityPolicy())
        self._system_prompt = SYSTEM_PROMPT

    def create_messages(
        self,
        user_request: str,
        tables: list[str] | None = None,
        schemas: list[str] | None = None,
    ) -> list[dict[str, str]]:
        """
        Create messages for OpenAI chat completion.

        Args:
            user_request: User's natural language request.
            tables: Available tables.
            schemas: Available schemas.

        Returns:
            List of message dictionaries.
        """
        context_parts = []
        if tables:
            context_parts.append(f"Available tables: {', '.join(tables)}")
        if schemas:
            context_parts.append(f"Available schemas: {', '.join(schemas)}")

        context = "\n".join(context_parts) if context_parts else "No specific schema provided."

        return [
            {"role": "system", "content": self._system_prompt},
            {"role": "user", "content": f"{context}\n\nUser request: {user_request}"},
        ]

    def validate_sql(self, sql: str) -> dict[str, Any]:
        """
        Validate generated SQL.

        Args:
            sql: SQL to validate.

        Returns:
            Validation result dictionary.
        """
        result = self._validator.validate(sql)

        return {
            "valid": result.is_valid,
            "sql": sql,
            "statement_type": result.statement_type,
            "violations": [
                {
                    "type": v.violation_type.value,
                    "message": v.message,
                }
                for v in result.violations
            ],
        }

    def generate_and_validate(
        self,
        user_request: str,
        sql: str,
        tables: list[str] | None = None,
        schemas: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Generate messages and validate SQL.

        Args:
            user_request: User's request.
            sql: Generated SQL to validate.
            tables: Available tables.
            schemas: Available schemas.

        Returns:
            Combined result with messages and validation.
        """
        messages = self.create_messages(user_request, tables, schemas)
        validation = self.validate_sql(sql)

        return {
            "messages": messages,
            "validation": validation,
            "safe_to_execute": validation["valid"],
        }
