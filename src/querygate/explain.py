"""
QueryGate EXPLAIN Mode and SQL Complexity Analyzer.

Provides safe EXPLAIN execution and query complexity estimation.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

import sqlglot
from sqlglot import exp

from .exceptions import SQLParseError
from .parser import extract_functions, extract_schemas, extract_tables


class ComplexityLevel(str, Enum):
    """SQL complexity levels."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass
class ComplexityResult:
    """Result of SQL complexity analysis."""

    level: ComplexityLevel
    score: int
    joins: int
    subqueries: int
    ctes: int
    unions: int
    window_functions: int
    aggregations: int
    nesting_depth: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level.value,
            "score": self.score,
            "joins": self.joins,
            "subqueries": self.subqueries,
            "ctes": self.ctes,
            "unions": self.unions,
            "window_functions": self.window_functions,
            "aggregations": self.aggregations,
            "nesting_depth": self.nesting_depth,
        }


@dataclass
class CostEstimate:
    """Estimated query cost without execution."""

    estimated_rows: int
    join_count: int
    subquery_count: int
    scan_count: int
    complexity_score: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "estimated_rows": self.estimated_rows,
            "join_count": self.join_count,
            "subquery_count": self.subquery_count,
            "scan_count": self.scan_count,
            "complexity_score": self.complexity_score,
        }


class ComplexityAnalyzer:
    """
    Analyzes SQL query complexity.

    Evaluates various structural features to estimate query complexity
    without executing the query.

    Example:
        analyzer = ComplexityAnalyzer()
        result = analyzer.analyze("SELECT * FROM a JOIN b ON a.id = b.id")
        print(result.level)  # ComplexityLevel.MEDIUM
    """

    def __init__(
        self,
        max_joins: int = 10,
        max_nesting: int = 5,
        max_ctes: int = 5,
        max_complexity: ComplexityLevel = ComplexityLevel.HIGH,
    ) -> None:
        self._max_joins = max_joins
        self._max_nesting = max_nesting
        self._max_ctes = max_ctes
        self._max_complexity = max_complexity

    def analyze(self, sql: str) -> ComplexityResult:
        """
        Analyze SQL complexity.

        Args:
            sql: SQL to analyze.

        Returns:
            ComplexityResult with analysis details.
        """
        try:
            ast = sqlglot.parse_one(sql, dialect="postgres")
        except Exception:
            return ComplexityResult(
                level=ComplexityLevel.HIGH,
                score=100,
                joins=0,
                subqueries=0,
                ctes=0,
                unions=0,
                window_functions=0,
                aggregations=0,
                nesting_depth=0,
            )

        joins = self._count_joins(ast)
        subqueries = self._count_subqueries(ast)
        ctes = self._count_ctes(ast)
        unions = self._count_unions(ast)
        window_functions = self._count_window_functions(ast)
        aggregations = self._count_aggregations(ast)
        nesting_depth = self._measure_nesting_depth(ast)

        score = self._calculate_score(
            joins, subqueries, ctes, unions, window_functions, aggregations, nesting_depth
        )
        level = self._score_to_level(score)

        return ComplexityResult(
            level=level,
            score=score,
            joins=joins,
            subqueries=subqueries,
            ctes=ctes,
            unions=unions,
            window_functions=window_functions,
            aggregations=aggregations,
            nesting_depth=nesting_depth,
        )

    def _count_joins(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, (exp.Join, exp.LeftJoin, exp.RightJoin, exp.FullJoin, exp.CrossJoin)):
                count += 1
        return count

    def _count_subqueries(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.Subquery):
                count += 1
        return count

    def _count_ctes(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.CTE):
                count += 1
        return count

    def _count_unions(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, (exp.Union, exp.Intersect, exp.Except)):
                count += 1
        return count

    def _count_window_functions(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.Window):
                count += 1
        return count

    def _count_aggregations(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max)):
                count += 1
        return count

    def _measure_nesting_depth(self, ast: exp.Expression, depth: int = 0) -> int:
        max_depth = depth
        for child in ast.children():
            child_depth = self._measure_nesting_depth(child, depth + 1)
            max_depth = max(max_depth, child_depth)
        return max_depth

    def _calculate_score(
        self,
        joins: int,
        subqueries: int,
        ctes: int,
        unions: int,
        window_functions: int,
        aggregations: int,
        nesting_depth: int,
    ) -> int:
        score = 0
        score += joins * 10
        score += subqueries * 15
        score += ctes * 5
        score += unions * 8
        score += window_functions * 12
        score += aggregations * 3
        score += nesting_depth * 5
        return score

    def _score_to_level(self, score: int) -> ComplexityLevel:
        if score < 20:
            return ComplexityLevel.LOW
        elif score < 50:
            return ComplexityLevel.MEDIUM
        return ComplexityLevel.HIGH

    def is_acceptable(self, sql: str) -> tuple[bool, str | None]:
        """
        Check if query complexity is within acceptable limits.

        Args:
            sql: SQL to check.

        Returns:
            Tuple of (is_acceptable, reason).
        """
        result = self.analyze(sql)

        max_scores = {
            ComplexityLevel.LOW: 20,
            ComplexityLevel.MEDIUM: 50,
            ComplexityLevel.HIGH: 100,
        }

        if result.score > max_scores.get(self._max_complexity, 100):
            return False, f"Query complexity {result.level.value} exceeds maximum {self._max_complexity.value}"

        if result.joins > self._max_joins:
            return False, f"Query has {result.joins} joins, maximum is {self._max_joins}"

        if result.nesting_depth > self._max_nesting:
            return False, f"Query nesting depth {result.nesting_depth} exceeds maximum {self._max_nesting}"

        if result.ctes > self._max_ctes:
            return False, f"Query has {result.ctes} CTEs, maximum is {self._max_ctes}"

        return True, None


class CostEstimator:
    """
    Estimates relative query cost without execution.

    Provides rough estimates based on query structure.
    """

    def estimate(self, sql: str) -> CostEstimate:
        """
        Estimate query cost.

        Args:
            sql: SQL to estimate.

        Returns:
            CostEstimate with cost metrics.
        """
        try:
            ast = sqlglot.parse_one(sql, dialect="postgres")
        except Exception:
            return CostEstimate(
                estimated_rows=0,
                join_count=0,
                subquery_count=0,
                scan_count=0,
                complexity_score=100,
            )

        joins = self._count_joins(ast)
        subqueries = self._count_subqueries(ast)
        scans = self._count_scans(ast)
        estimated_rows = self._estimate_rows(ast, joins, subqueries)
        complexity = self._estimate_complexity(joins, subqueries, scans)

        return CostEstimate(
            estimated_rows=estimated_rows,
            join_count=joins,
            subquery_count=subqueries,
            scan_count=scans,
            complexity_score=complexity,
        )

    def _count_joins(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, (exp.Join, exp.LeftJoin, exp.RightJoin, exp.FullJoin, exp.CrossJoin)):
                count += 1
        return count

    def _count_subqueries(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.Subquery):
                count += 1
        return count

    def _count_scans(self, ast: exp.Expression) -> int:
        count = 0
        for node in ast.walk():
            if isinstance(node, exp.Table):
                count += 1
        return count

    def _estimate_rows(self, ast: exp.Expression, joins: int, subqueries: int) -> int:
        base_estimate = 1000
        join_multiplier = 10 ** min(joins, 3)
        subquery_multiplier = 10 ** min(subqueries, 2)
        return base_estimate * join_multiplier * subquery_multiplier

    def _estimate_complexity(self, joins: int, subqueries: int, scans: int) -> int:
        return joins * 10 + subqueries * 15 + scans * 5


def explain_query(sql: str, dialect: str = "postgres") -> dict[str, Any]:
    """
    Parse and analyze a query in EXPLAIN mode.

    Args:
        sql: SQL to explain.
        dialect: SQL dialect.

    Returns:
        Dictionary with query analysis.
    """
    try:
        ast = sqlglot.parse_one(sql, dialect=dialect)
    except Exception as e:
        return {"error": str(e), "valid": False}

    analyzer = ComplexityAnalyzer()
    estimator = CostEstimator()

    tables = extract_tables(ast)
    schemas = extract_schemas(ast)
    functions = extract_functions(ast)

    complexity = analyzer.analyze(sql)
    cost = estimator.estimate(sql)

    return {
        "valid": True,
        "statement_type": type(ast).__name__,
        "tables": tables,
        "schemas": schemas,
        "functions": functions,
        "complexity": complexity.to_dict(),
        "cost": cost.to_dict(),
    }
