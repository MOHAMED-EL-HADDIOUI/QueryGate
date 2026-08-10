"""
Tests for QueryGate SQL Parser.

Tests SQL parsing, table extraction, and schema extraction.
"""

import pytest

from querygate.exceptions import SQLParseError
from querygate.parser import (
    extract_functions,
    extract_schemas,
    extract_tables,
    parse_sql,
    parse_sql_safe,
)


class TestSQLParsing:
    """Test SQL parsing functionality."""

    def test_parse_simple_select(self):
        """Simple SELECT should parse correctly."""
        result = parse_sql("SELECT * FROM employees")
        assert result.ast is not None
        assert result.statement_type == "Select"
        assert result.original_sql == "SELECT * FROM employees"

    def test_parse_select_with_columns(self):
        """SELECT with columns should parse correctly."""
        result = parse_sql("SELECT id, name FROM employees")
        assert result.ast is not None
        assert result.statement_type == "Select"

    def test_parse_with_cte(self):
        """WITH ... SELECT should parse correctly."""
        result = parse_sql("WITH cte AS (SELECT * FROM employees) SELECT * FROM cte")
        assert result.ast is not None
        # sqlglot wraps CTE in a With node, but the outer type may be Select
        assert result.statement_type in ("With", "Select")

    def test_parse_explain(self):
        """EXPLAIN should parse correctly."""
        result = parse_sql("EXPLAIN SELECT * FROM employees")
        assert result.ast is not None

    def test_parse_empty_sql(self):
        """Empty SQL should raise SQLParseError."""
        with pytest.raises(SQLParseError):
            parse_sql("")

    def test_parse_whitespace_only(self):
        """Whitespace-only SQL should raise SQLParseError."""
        with pytest.raises(SQLParseError):
            parse_sql("   ")

    def test_parse_malformed_sql(self):
        """Malformed SQL should raise SQLParseError."""
        with pytest.raises(SQLParseError):
            parse_sql("SELECT * FROM WHERE")

    def test_parse_sql_safe_valid(self):
        """parse_sql_safe should return result for valid SQL."""
        result = parse_sql_safe("SELECT * FROM employees")
        assert result is not None
        assert result.ast is not None

    def test_parse_sql_safe_invalid(self):
        """parse_sql_safe should return None for completely invalid SQL."""
        # "INVALID SQL" might parse as an alias, so use truly invalid syntax
        result = parse_sql_safe("SELECT * FROM WHERE")
        assert result is None


class TestTableExtraction:
    """Test table extraction from ASTs."""

    def test_extract_single_table(self):
        """Extract single table from SELECT."""
        result = parse_sql("SELECT * FROM employees")
        tables = extract_tables(result.ast)
        assert "employees" in tables

    def test_extract_multiple_tables(self):
        """Extract multiple tables from JOIN."""
        result = parse_sql(
            "SELECT * FROM employees JOIN departments ON employees.dept_id = departments.id"
        )
        tables = extract_tables(result.ast)
        assert "employees" in tables
        assert "departments" in tables

    def test_extract_table_with_schema(self):
        """Extract table name from schema.table."""
        result = parse_sql("SELECT * FROM public.employees")
        tables = extract_tables(result.ast)
        assert "employees" in tables

    def test_extract_table_from_subquery(self):
        """Extract table from subquery."""
        result = parse_sql(
            "SELECT * FROM employees WHERE id IN (SELECT id FROM departments)"
        )
        tables = extract_tables(result.ast)
        assert "employees" in tables
        assert "departments" in tables

    def test_extract_table_from_cte(self):
        """Extract table from CTE."""
        result = parse_sql(
            "WITH cte AS (SELECT * FROM employees) SELECT * FROM cte"
        )
        tables = extract_tables(result.ast)
        assert "employees" in tables

    def test_extract_no_tables(self):
        """SELECT without FROM should extract no tables."""
        result = parse_sql("SELECT 1")
        tables = extract_tables(result.ast)
        assert len(tables) == 0


class TestSchemaExtraction:
    """Test schema extraction from ASTs."""

    def test_extract_schema(self):
        """Extract schema from schema.table."""
        result = parse_sql("SELECT * FROM public.employees")
        schemas = extract_schemas(result.ast)
        assert "public" in schemas

    def test_extract_multiple_schemas(self):
        """Extract multiple schemas."""
        result = parse_sql(
            "SELECT * FROM public.employees JOIN analytics.sales ON public.employees.id = analytics.sales.employee_id"
        )
        schemas = extract_schemas(result.ast)
        assert "public" in schemas
        assert "analytics" in schemas

    def test_extract_no_schema(self):
        """Table without schema should extract no schema."""
        result = parse_sql("SELECT * FROM employees")
        schemas = extract_schemas(result.ast)
        assert len(schemas) == 0


class TestFunctionExtraction:
    """Test function extraction from ASTs."""

    def test_extract_function(self):
        """Extract function from query."""
        result = parse_sql("SELECT COUNT(*) FROM employees")
        functions = extract_functions(result.ast)
        assert "count" in functions

    def test_extract_multiple_functions(self):
        """Extract multiple functions."""
        result = parse_sql(
            "SELECT COUNT(*), MAX(salary), MIN(salary) FROM employees"
        )
        functions = extract_functions(result.ast)
        assert "count" in functions
        assert "max" in functions
        assert "min" in functions

    def test_extract_no_functions(self):
        """Query without functions should extract none."""
        result = parse_sql("SELECT * FROM employees")
        functions = extract_functions(result.ast)
        assert len(functions) == 0

    def test_extract_anonymous_function(self):
        """Extract anonymous function."""
        result = parse_sql("SELECT pg_sleep(1)")
        functions = extract_functions(result.ast)
        assert "pg_sleep" in functions
