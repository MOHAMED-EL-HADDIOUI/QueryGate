"""
Tests for the QueryGate exception hierarchy.
"""

from __future__ import annotations

from querygate.exceptions import (
    ConnectionError,
    ExecutionError,
    FunctionDeniedError,
    InjectionDetectedError,
    MultipleStatementError,
    QueryGateError,
    QueryTimeoutError,
    SchemaAccessDeniedError,
    SQLParseError,
    StatementDeniedError,
    TableAccessDeniedError,
    ValidationError,
)


class TestBaseException:
    def test_reason_defaults_to_message(self):
        err = QueryGateError("boom")
        assert err.reason == "boom"

    def test_reason_override(self):
        err = QueryGateError("boom", reason="root cause")
        assert err.reason == "root cause"
        assert str(err) == "boom"

    def test_hierarchy(self):
        assert issubclass(SQLParseError, QueryGateError)
        assert issubclass(ValidationError, QueryGateError)
        assert issubclass(StatementDeniedError, ValidationError)
        assert issubclass(ExecutionError, QueryGateError)


class TestSpecificExceptions:
    def test_sql_parse_error_reason(self):
        err = SQLParseError()
        assert "Malformed SQL" in err.reason

    def test_statement_denied(self):
        err = StatementDeniedError("Drop")
        assert "Drop" in str(err)

    def test_table_access_denied(self):
        err = TableAccessDeniedError("pg_authid")
        assert "pg_authid" in str(err)

    def test_schema_access_denied(self):
        err = SchemaAccessDeniedError("pg_catalog")
        assert "pg_catalog" in str(err)

    def test_function_denied(self):
        err = FunctionDeniedError("pg_sleep")
        assert "pg_sleep" in str(err)

    def test_multiple_statement(self):
        err = MultipleStatementError()
        assert "Multiple statements" in str(err)

    def test_injection_detected(self):
        err = InjectionDetectedError()
        assert "injection" in str(err).lower()

    def test_execution_error(self):
        err = ExecutionError()
        assert "failed" in str(err).lower()

    def test_query_timeout(self):
        err = QueryTimeoutError(4.5)
        assert "4.5" in str(err)

    def test_connection_error(self):
        err = ConnectionError()
        assert "connect" in str(err).lower()
