"""
QueryGate AST Validator.

Validates SQL ASTs against security policies.
Inspects AST nodes, not strings.
"""

from __future__ import annotations

import logging

import sqlglot
from sqlglot import exp

from .exceptions import (
    FunctionDeniedError,
    InjectionDetectedError,
    MultipleStatementError,
    SchemaAccessDeniedError,
    StatementDeniedError,
    TableAccessDeniedError,
    ValidationError,
)
from .models import SecurityViolation, SQLValidationResult, ValidationStatus, ViolationType
from .parser import extract_functions, extract_schemas, extract_tables, parse_sql
from .policies import SecurityPolicy

logger = logging.getLogger("querygate.validator")


class ASTValidator:
    """
    Validates SQL ASTs against a SecurityPolicy.

    Features:
    - Statement type validation
    - Table access control
    - Schema access control
    - Function blocking
    - Recursive CTE detection
    - Nesting depth limits
    - Cartesian join detection
    - IN clause size limits

    Example:
        policy = SecurityPolicy(allowed_tables=["employees"])
        validator = ASTValidator(policy)
        result = validator.validate("SELECT * FROM employees")
        assert result.is_valid
    """

    def __init__(
        self,
        policy: SecurityPolicy | None = None,
        max_joins: int = 10,
        max_nesting_depth: int = 5,
        max_in_clause_size: int = 1000,
        block_recursive_cte: bool = True,
        block_cartesian_join: bool = True,
    ) -> None:
        self.policy = policy or SecurityPolicy()
        self._max_joins = max_joins
        self._max_nesting_depth = max_nesting_depth
        self._max_in_clause_size = max_in_clause_size
        self._block_recursive_cte = block_recursive_cte
        self._block_cartesian_join = block_cartesian_join

    def validate(self, sql: str) -> SQLValidationResult:
        """
        Validate a SQL statement against the security policy.

        This method parses the SQL into an AST and inspects the AST nodes.
        It does NOT use regex or string-based validation.

        Args:
            sql: The SQL string to validate.

        Returns:
            SQLValidationResult with validation outcome.
        """
        violations: list[SecurityViolation] = []

        # Step 1: Parse SQL into AST
        try:
            parse_result = parse_sql(sql)
        except Exception:
            return SQLValidationResult(
                status=ValidationStatus.FAIL,
                sql=sql,
                violations=[
                    SecurityViolation(
                        violation_type=ViolationType.PARSE_ERROR,
                        message="Failed to parse SQL statement.",
                    )
                ],
            )

        ast = parse_result.ast
        statement_type = parse_result.statement_type

        # Step 2: Validate statement type
        statement_violations = self._validate_statement_type(ast, statement_type)
        violations.extend(statement_violations)

        # If statement type is invalid, skip further checks
        if statement_violations:
            return SQLValidationResult(
                status=ValidationStatus.FAIL,
                sql=sql,
                statement_type=statement_type,
                violations=violations,
            )

        # Step 3: Validate tables
        table_violations = self._validate_tables(ast)
        violations.extend(table_violations)

        # Step 4: Validate schemas
        schema_violations = self._validate_schemas(ast)
        violations.extend(schema_violations)

        # Step 5: Validate functions
        function_violations = self._validate_functions(ast)
        violations.extend(function_violations)

        # Step 6: Security enhancements
        security_violations = self._validate_security(ast)
        violations.extend(security_violations)

        # Determine overall status
        status = ValidationStatus.PASS if not violations else ValidationStatus.FAIL

        result = SQLValidationResult(
            status=status,
            sql=sql,
            statement_type=statement_type,
            violations=violations,
        )

        if violations:
            logger.warning(
                "Validation failed for SQL '%s': %s",
                sql[:100],
                [v.message for v in violations],
            )

        return result

    def _validate_statement_type(
        self, ast: exp.Expression, statement_type: str
    ) -> list[SecurityViolation]:
        """Validate that the statement type is allowed."""
        violations: list[SecurityViolation] = []

        # Check if it's a SELECT-like statement
        allowed_types = {"Select", "Union", "Intersect", "Except", "Subqueryable"}

        # WITH clause should be allowed (it wraps a SELECT)
        if isinstance(ast, exp.With):
            # WITH ... SELECT is allowed
            return violations

        # Handle Block (multiple statements) - reject them
        if statement_type == "Block":
            violations.append(
                SecurityViolation(
                    violation_type=ViolationType.STATEMENT_DENIED,
                    message="Multiple statements are not allowed.",
                    details={"statement_type": statement_type},
                )
            )
            return violations

        # Handle Command (EXPLAIN, etc.) - check if it's wrapping a SELECT
        if statement_type == "Command":
            # Check if the command is EXPLAIN
            if isinstance(ast, exp.Command) and ast.name.upper() == "EXPLAIN":
                return violations
            violations.append(
                SecurityViolation(
                    violation_type=ViolationType.STATEMENT_DENIED,
                    message=f"Only SELECT queries are permitted. Got: {statement_type}",
                    details={"statement_type": statement_type},
                )
            )
            return violations

        if statement_type not in allowed_types:
            # Check for blocked statements explicitly
            blocked_types = {
                "Drop",
                "Delete",
                "Insert",
                "Update",
                "Truncate",
                "Alter",
                "Create",
                "Grant",
                "Revoke",
                "Merge",
                "Call",
                "Copy",
                "Do",
                "Comment",
                "Vacuum",
            }

            violations.append(
                SecurityViolation(
                    violation_type=ViolationType.STATEMENT_DENIED,
                    message=f"Only SELECT queries are permitted. Got: {statement_type}",
                    details={"statement_type": statement_type},
                )
            )

        return violations

    def _validate_tables(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Validate that all accessed tables are allowed."""
        violations: list[SecurityViolation] = []
        tables = extract_tables(ast)

        for table_name in tables:
            if not self.policy.is_table_allowed(table_name):
                violations.append(
                    SecurityViolation(
                        violation_type=ViolationType.TABLE_DENIED,
                        message=f"Access to table '{table_name}' is forbidden.",
                        details={"table_name": table_name},
                    )
                )

        return violations

    def _validate_schemas(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Validate that all accessed schemas are allowed."""
        violations: list[SecurityViolation] = []
        schemas = extract_schemas(ast)

        for schema_name in schemas:
            if not self.policy.is_schema_allowed(schema_name):
                violations.append(
                    SecurityViolation(
                        violation_type=ViolationType.SCHEMA_DENIED,
                        message=f"Access to schema '{schema_name}' is forbidden.",
                        details={"schema_name": schema_name},
                    )
                )

        return violations

    def _validate_functions(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Validate that no blocked functions are used."""
        violations: list[SecurityViolation] = []
        functions = extract_functions(ast)

        for func_name in functions:
            if self.policy.is_function_blocked(func_name):
                violations.append(
                    SecurityViolation(
                        violation_type=ViolationType.FUNCTION_DENIED,
                        message=f"Function {func_name}() is not allowed.",
                        details={"function_name": func_name},
                    )
                )

        return violations

    def _validate_security(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Validate security constraints."""
        violations: list[SecurityViolation] = []

        # Check for recursive CTEs
        if self._block_recursive_cte:
            violations.extend(self._check_recursive_cte(ast))

        # Check nesting depth
        nesting_depth = self._measure_nesting_depth(ast)
        if nesting_depth > self._max_nesting_depth:
            violations.append(
                SecurityViolation(
                    violation_type=ViolationType.POLICY_VIOLATION,
                    message=f"Query nesting depth {nesting_depth} exceeds maximum {self._max_nesting_depth}.",
                    details={"nesting_depth": nesting_depth, "max": self._max_nesting_depth},
                )
            )

        # Check join count
        join_count = self._count_joins(ast)
        if join_count > self._max_joins:
            violations.append(
                SecurityViolation(
                    violation_type=ViolationType.POLICY_VIOLATION,
                    message=f"Query has {join_count} joins, maximum allowed is {self._max_joins}.",
                    details={"join_count": join_count, "max": self._max_joins},
                )
            )

        # Check for Cartesian joins
        if self._block_cartesian_join:
            violations.extend(self._check_cartesian_joins(ast))

        # Check IN clause size
        violations.extend(self._check_in_clause_size(ast))

        return violations

    def _check_recursive_cte(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Check for recursive CTE usage."""
        violations: list[SecurityViolation] = []
        for node in ast.walk():
            if isinstance(node, exp.CTE):
                if hasattr(node, "recursive") and node.recursive:
                    violations.append(
                        SecurityViolation(
                            violation_type=ViolationType.POLICY_VIOLATION,
                            message="Recursive CTEs are not allowed.",
                            details={"cte_name": node.alias},
                        )
                    )
        return violations

    def _measure_nesting_depth(self, ast: exp.Expression, depth: int = 0) -> int:
        """Measure maximum nesting depth of subqueries."""
        max_depth = depth
        for key, value in ast.args.items():
            if isinstance(value, exp.Subquery):
                child_depth = self._measure_nesting_depth(value, depth + 1)
                max_depth = max(max_depth, child_depth)
            elif isinstance(value, exp.Expression):
                child_depth = self._measure_nesting_depth(value, depth)
                max_depth = max(max_depth, child_depth)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, exp.Subquery):
                        child_depth = self._measure_nesting_depth(item, depth + 1)
                        max_depth = max(max_depth, child_depth)
                    elif isinstance(item, exp.Expression):
                        child_depth = self._measure_nesting_depth(item, depth)
                        max_depth = max(max_depth, child_depth)
        return max_depth

    def _count_joins(self, ast: exp.Expression) -> int:
        """Count the number of joins."""
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.Join):
                count += 1
        return count

    def _check_cartesian_joins(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Check for Cartesian joins (joins without ON clause)."""
        violations: list[SecurityViolation] = []
        for node in ast.walk():
            if isinstance(node, exp.Join):
                if node.on is None and node.kind != "CROSS":
                    violations.append(
                        SecurityViolation(
                            violation_type=ViolationType.POLICY_VIOLATION,
                            message="Cartesian joins (joins without ON clause) are not allowed.",
                            details={"join_type": node.kind},
                        )
                    )
        return violations

    def _check_in_clause_size(self, ast: exp.Expression) -> list[SecurityViolation]:
        """Check for excessively large IN clauses."""
        violations: list[SecurityViolation] = []
        for node in ast.walk():
            if isinstance(node, exp.In):
                if node.expressions and len(node.expressions) > self._max_in_clause_size:
                    violations.append(
                        SecurityViolation(
                            violation_type=ViolationType.POLICY_VIOLATION,
                            message=f"IN clause has {len(node.expressions)} elements, maximum is {self._max_in_clause_size}.",
                            details={
                                "clause_size": len(node.expressions),
                                "max": self._max_in_clause_size,
                            },
                        )
                    )
        return violations

    def explain_rejection(self, sql: str) -> dict[str, str]:
        """
        Provide an explainable rejection with reason, policy, and suggestion.

        Args:
            sql: The rejected SQL.

        Returns:
            Dictionary with rejection details.
        """
        result = self.validate(sql)
        if result.is_valid:
            return {"status": "valid"}

        if not result.violations:
            return {
                "reason": "Unknown validation error",
                "policy": "default",
                "suggestion": "Review the query and try again.",
            }

        violation = result.violations[0]
        suggestions = {
            ViolationType.STATEMENT_DENIED: "Use SELECT instead.",
            ViolationType.TABLE_DENIED: "Use an allowed table.",
            ViolationType.SCHEMA_DENIED: "Use an allowed schema.",
            ViolationType.FUNCTION_DENIED: "Remove the blocked function.",
            ViolationType.POLICY_VIOLATION: "Simplify the query.",
            ViolationType.PARSE_ERROR: "Fix the SQL syntax.",
        }

        return {
            "reason": violation.message,
            "policy": f"Read-only mode - {violation.violation_type.value}",
            "detected": str(violation.details),
            "suggestion": suggestions.get(violation.violation_type, "Review the query."),
        }


def validate_sql(sql: str, policy: SecurityPolicy | None = None) -> SQLValidationResult:
    """
    Convenience function to validate SQL against a policy.

    Args:
        sql: The SQL string to validate.
        policy: The security policy to validate against.

    Returns:
        SQLValidationResult with validation outcome.
    """
    validator = ASTValidator(policy)
    return validator.validate(sql)
