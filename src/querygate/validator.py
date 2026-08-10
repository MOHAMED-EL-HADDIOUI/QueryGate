"""
QueryGate AST Validator.

Validates SQL ASTs against security policies.
Inspects AST nodes, not strings.
"""

from __future__ import annotations

import logging
import shlex
from typing import TYPE_CHECKING

from sqlglot import exp

from .models import (
    RejectionExplanation,
    SecurityViolation,
    SQLValidationResult,
    ValidationStatus,
    ViolationType,
)
from .parser import (
    ParseResult,
    extract_functions,
    extract_schemas,
    extract_tables,
    parse_sql,
)
from .policies import SecurityPolicy

if TYPE_CHECKING:
    from .metrics import MetricsCollector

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
        metrics: MetricsCollector | None = None,
    ) -> None:
        self.policy = policy or SecurityPolicy()
        self._max_joins = max_joins
        self._max_nesting_depth = max_nesting_depth
        self._max_in_clause_size = max_in_clause_size
        self._block_recursive_cte = block_recursive_cte
        self._block_cartesian_join = block_cartesian_join
        self._metrics = metrics

    def _record_parse(self, sql: str) -> ParseResult | None:
        """Parse SQL, recording parse latency and errors when metrics are enabled."""
        if self._metrics is None:
            try:
                return parse_sql(sql)
            except Exception:
                return None

        from .metrics import track_latency

        try:
            with track_latency(self._metrics.parse_latency):
                return parse_sql(sql)
        except Exception:
            self._metrics.parse_errors.inc()
            return None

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
        parse_result = self._record_parse(sql)
        if parse_result is None:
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

        # EXPLAIN commands wrap an inner statement: validate the wrapped statement
        # with the full pipeline (statement type, tables, schemas, functions).
        inner = self._extract_explain_inner(ast)
        if inner is not None:
            inner_result = self.validate(inner)
            if not inner_result.is_valid:
                violations.extend(inner_result.violations)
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

    def _extract_explain_inner(self, ast: exp.Expr) -> str | None:
        """
        Extract the inner statement of an EXPLAIN command as raw SQL.

        EXPLAIN commands are parsed by sqlglot as ``exp.Command`` nodes whose
        ``expression`` is the raw inner text (including EXPLAIN options such as
        ``ANALYZE`` or ``(ANALYZE, VERBOSE)``). This strips the leading options
        and returns the wrapped statement so it can be validated with the full
        pipeline.

        Returns None when the node is not an EXPLAIN command or the inner
        statement cannot be isolated.
        """
        if not isinstance(ast, exp.Command) or ast.name.upper() != "EXPLAIN":
            return None

        expression = ast.expression
        if isinstance(expression, exp.Literal):
            inner = expression.this
        elif isinstance(expression, str):
            inner = expression
        else:
            return None

        if not inner or not inner.strip():
            return None

        # Strip leading EXPLAIN options: ANALYZE, VERBOSE, BUFFERS, COSTS,
        # TIMING, SUMMARY, SETTINGS, WAL, GENERIC_PLAN, MEMORY, SERIALIZE,
        # FORMAT <value> and parenthesized option lists.
        options = {
            "ANALYZE",
            "VERBOSE",
            "BUFFERS",
            "COSTS",
            "TIMING",
            "SUMMARY",
            "SETTINGS",
            "WAL",
            "GENERIC_PLAN",
            "MEMORY",
            "SERIALIZE",
        }

        tokens = shlex.split(inner)
        idx = 0
        while idx < len(tokens):
            token = tokens[idx].upper()
            if token in options:
                idx += 1
                if token == "FORMAT":
                    idx += 1
                continue
            if token.startswith("("):
                # Consume a parenthesized option list, which may span tokens.
                depth = token.count("(") - token.count(")")
                idx += 1
                while idx < len(tokens) and depth > 0:
                    depth += tokens[idx].count("(") - tokens[idx].count(")")
                    idx += 1
                continue
            break

        remainder = " ".join(tokens[idx:]).strip()
        if not remainder:
            return None
        return remainder

    def _validate_statement_type(
        self, ast: exp.Expr, statement_type: str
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
            violations.append(
                SecurityViolation(
                    violation_type=ViolationType.STATEMENT_DENIED,
                    message=f"Only SELECT queries are permitted. Got: {statement_type}",
                    details={"statement_type": statement_type},
                )
            )

        return violations

    def _validate_tables(self, ast: exp.Expr) -> list[SecurityViolation]:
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

    def _validate_schemas(self, ast: exp.Expr) -> list[SecurityViolation]:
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

    def _validate_functions(self, ast: exp.Expr) -> list[SecurityViolation]:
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

    def _validate_security(self, ast: exp.Expr) -> list[SecurityViolation]:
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

    def _check_recursive_cte(self, ast: exp.Expr) -> list[SecurityViolation]:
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

    def _measure_nesting_depth(self, ast: exp.Expr, depth: int = 0) -> int:
        """Measure maximum nesting depth of subqueries."""
        max_depth = depth
        for key, value in ast.args.items():
            if isinstance(value, exp.Subquery):
                child_depth = self._measure_nesting_depth(value, depth + 1)
                max_depth = max(max_depth, child_depth)
            elif isinstance(value, exp.Expr):
                child_depth = self._measure_nesting_depth(value, depth)
                max_depth = max(max_depth, child_depth)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, exp.Subquery):
                        child_depth = self._measure_nesting_depth(item, depth + 1)
                        max_depth = max(max_depth, child_depth)
                    elif isinstance(item, exp.Expr):
                        child_depth = self._measure_nesting_depth(item, depth)
                        max_depth = max(max_depth, child_depth)
        return max_depth

    def _count_joins(self, ast: exp.Expr) -> int:
        """Count the number of joins."""
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.Join):
                count += 1
        return count

    def _check_cartesian_joins(self, ast: exp.Expr) -> list[SecurityViolation]:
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

    def _check_in_clause_size(self, ast: exp.Expr) -> list[SecurityViolation]:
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
        explanation = self.explain_rejection_model(sql)
        return explanation.model_dump(exclude_none=True)

    def explain_rejection_model(self, sql: str) -> RejectionExplanation:
        """
        Return a structured RejectionExplanation for a rejected query.

        Args:
            sql: The rejected SQL.

        Returns:
            RejectionExplanation with reason, policy, and suggestion.
        """
        return rejection_explanation_for_result(self.validate(sql)) or RejectionExplanation(
            reason="Query is valid.",
            policy="default",
        )


def rejection_explanation_for_result(
    result: SQLValidationResult,
) -> RejectionExplanation | None:
    """Build a RejectionExplanation from a validation result, or None when valid."""
    if result.is_valid:
        return None

    if not result.violations:
        return RejectionExplanation(
            reason="Unknown validation error",
            policy="default",
            suggestion="Review the query and try again.",
        )

    violation = result.violations[0]
    suggestions = {
        ViolationType.STATEMENT_DENIED: "Use SELECT instead.",
        ViolationType.TABLE_DENIED: "Use an allowed table.",
        ViolationType.SCHEMA_DENIED: "Use an allowed schema.",
        ViolationType.FUNCTION_DENIED: "Remove the blocked function.",
        ViolationType.POLICY_VIOLATION: "Simplify the query.",
        ViolationType.PARSE_ERROR: "Fix the SQL syntax.",
    }

    affected = None
    if violation.violation_type == ViolationType.TABLE_DENIED:
        affected = violation.details.get("table_name")
    elif violation.violation_type == ViolationType.SCHEMA_DENIED:
        affected = violation.details.get("schema_name")
    elif violation.violation_type == ViolationType.FUNCTION_DENIED:
        affected = violation.details.get("function_name")

    return RejectionExplanation(
        reason=violation.message,
        policy=f"Read-only mode - {violation.violation_type.value}",
        violation_type=violation.violation_type.value,
        affected_object=affected,
        suggestion=suggestions.get(violation.violation_type, "Review the query."),
        details=violation.details,
    )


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
