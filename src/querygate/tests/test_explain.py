"""
Tests for QueryGate EXPLAIN mode, complexity analysis, and cost estimation.
"""

from __future__ import annotations

import pytest

from querygate.explain import (
    ComplexityAnalyzer,
    ComplexityLevel,
    CostEstimator,
    explain_query,
)


class TestComplexityAnalyzer:
    def setup_method(self):
        self.analyzer = ComplexityAnalyzer()

    def test_simple_select_low(self):
        result = self.analyzer.analyze("SELECT id FROM employees")
        assert result.score >= 0
        assert result.joins == 0
        assert result.subqueries == 0

    def test_join_detected(self):
        result = self.analyzer.analyze(
            "SELECT * FROM a JOIN b ON a.id = b.id JOIN c ON b.id = c.id"
        )
        assert result.joins == 2

    def test_subquery_detected(self):
        result = self.analyzer.analyze(
            "SELECT * FROM (SELECT id FROM employees) sub"
        )
        assert result.subqueries >= 1

    def test_cte_detected(self):
        result = self.analyzer.analyze(
            "WITH cte AS (SELECT id FROM employees) SELECT * FROM cte"
        )
        assert result.ctes == 1

    def test_union_detected(self):
        result = self.analyzer.analyze(
            "SELECT id FROM a UNION SELECT id FROM b"
        )
        assert result.unions >= 1

    def test_window_function_detected(self):
        result = self.analyzer.analyze(
            "SELECT ROW_NUMBER() OVER (ORDER BY id) FROM employees"
        )
        assert result.window_functions >= 1

    def test_aggregation_detected(self):
        result = self.analyzer.analyze("SELECT COUNT(*) FROM employees")
        assert result.aggregations >= 1

    def test_to_dict(self):
        result = self.analyzer.analyze("SELECT id FROM employees")
        d = result.to_dict()
        assert d["level"] in ("LOW", "MEDIUM", "HIGH")
        assert "score" in d

    def test_parse_error_returns_high(self):
        result = self.analyzer.analyze("NOT SQL AT ALL")
        assert result.level == ComplexityLevel.HIGH
        assert result.score == 100

    @pytest.mark.parametrize(
        ("sql", "expected"),
        [
            ("SELECT id FROM employees", True),
            (
                "SELECT * FROM a JOIN b ON a.id = b.id JOIN c ON b.id = c.id",
                False,
            ),
        ],
    )
    def test_is_acceptable(self, sql, expected):
        analyzer = ComplexityAnalyzer(max_joins=1)
        acceptable, reason = analyzer.is_acceptable(sql)
        assert acceptable is expected
        if not expected:
            assert reason is not None

    def test_is_acceptable_nesting(self):
        analyzer = ComplexityAnalyzer(max_nesting=2)
        acceptable, reason = analyzer.is_acceptable(
            "SELECT 1 FROM (SELECT 1 FROM (SELECT 1 FROM employees) x) y"
        )
        assert acceptable is False
        assert "nesting" in reason


class TestCostEstimator:
    def setup_method(self):
        self.estimator = CostEstimator()

    def test_estimate_simple(self):
        cost = self.estimator.estimate("SELECT * FROM employees")
        assert cost.scan_count >= 1
        assert cost.estimated_rows >= 1000
        assert cost.complexity_score >= 0

    def test_estimate_joins_increase_rows(self):
        simple = self.estimator.estimate("SELECT * FROM a")
        joined = self.estimator.estimate("SELECT * FROM a JOIN b ON a.id = b.id")
        assert joined.estimated_rows > simple.estimated_rows

    def test_estimate_parse_error(self):
        cost = self.estimator.estimate("NOT VALID SQL HERE")
        assert cost.estimated_rows == 0
        assert cost.complexity_score == 100

    def test_to_dict(self):
        d = self.estimator.estimate("SELECT * FROM employees").to_dict()
        assert "estimated_rows" in d
        assert "join_count" in d


class TestExplainQuery:
    def test_explain_valid(self):
        result = explain_query("SELECT * FROM employees")
        assert result["valid"] is True
        assert "tables" in result
        assert "complexity" in result
        assert "cost" in result

    def test_explain_invalid(self):
        result = explain_query("THIS IS NOT SQL; FOO BAR @@@")
        assert result["valid"] is False
        assert "error" in result

    def test_explain_extracts_tables(self):
        result = explain_query("SELECT * FROM employees JOIN departments ON employees.id = departments.id")
        assert any("employees" in t for t in result["tables"])
        assert any("departments" in t for t in result["tables"])
