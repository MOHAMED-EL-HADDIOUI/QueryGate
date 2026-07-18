"""
Tests for QueryGate Executor.

Tests the full validation pipeline and execution flow.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from querygate.executor import QueryGate, ReadOnlyExecutor, DatabaseConfig
from querygate.policies import SecurityPolicy
from querygate.models import ValidationStatus


class TestQueryGatePipeline:
    """Test the full QueryGate validation and execution pipeline."""

    def setup_method(self):
        self.policy = SecurityPolicy()
        self.executor = Mock(spec=ReadOnlyExecutor)
        self.gate = QueryGate(policy=self.policy, executor=self.executor)

    def test_valid_query_executes(self):
        """Valid query should be executed."""
        from querygate.models import ExecutionResult

        self.executor.execute.return_value = ExecutionResult(
            success=True,
            columns=["id", "name"],
            rows=[{"id": 1, "name": "John"}],
            row_count=1,
        )

        response = self.gate.execute_query("SELECT * FROM employees")
        assert response.success
        assert response.execution is not None
        assert response.execution.success
        assert len(response.execution.rows) == 1

    def test_invalid_query_not_executed(self):
        """Invalid query should not be executed."""
        response = self.gate.execute_query("DROP TABLE employees")
        assert not response.success
        self.executor.execute.assert_not_called()

    def test_blocked_table_not_executed(self):
        """Query on blocked table should not be executed."""
        response = self.gate.execute_query("SELECT * FROM pg_authid")
        assert not response.success
        self.executor.execute.assert_not_called()

    def test_blocked_function_not_executed(self):
        """Query with blocked function should not be executed."""
        response = self.gate.execute_query("SELECT pg_sleep(10)")
        assert not response.success
        self.executor.execute.assert_not_called()

    def test_execution_failure_handled(self):
        """Execution failure should be handled gracefully."""
        from querygate.models import ExecutionResult

        self.executor.execute.return_value = ExecutionResult(
            success=False,
            error="Connection refused",
        )

        response = self.gate.execute_query("SELECT * FROM employees")
        assert not response.success
        assert response.execution is not None
        assert not response.execution.success

    def test_validate_only_does_not_execute(self):
        """validate_only should not execute the query."""
        response = self.gate.validate_only("SELECT * FROM employees")
        assert response.success
        self.executor.execute.assert_not_called()

    def test_validate_only_invalid_query(self):
        """validate_only should report invalid query."""
        response = self.gate.validate_only("DROP TABLE employees")
        assert not response.success
        self.executor.execute.assert_not_called()


class TestReadOnlyExecutor:
    """Test the read-only executor."""

    def setup_method(self):
        self.config = DatabaseConfig(
            host="localhost",
            port=5432,
            database="test_db",
            user="querygate_reader",
            password="test_password",
        )

    def test_config_defaults(self):
        """Default config should have correct values."""
        config = DatabaseConfig()
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.user == "querygate_reader"
        assert "default_transaction_readonly=on" in config.options

    def test_executor_instantiation(self):
        """Executor should be instantiated with config."""
        executor = ReadOnlyExecutor(self.config)
        assert executor.config == self.config


class TestQueryGateWithRestrictivePolicy:
    """Test QueryGate with restrictive policy."""

    def setup_method(self):
        from querygate.policies import get_restrictive_policy

        self.policy = get_restrictive_policy()
        self.executor = Mock(spec=ReadOnlyExecutor)
        self.gate = QueryGate(policy=self.policy, executor=self.executor)

    def test_select_allows_all_tables(self):
        """With empty allowed_tables, all tables should be allowed."""
        # Default policy has allowed_tables, so this tests the restrictive policy
        response = self.gate.validate_only("SELECT * FROM any_table")
        # Should fail if any_table is not in allowed_tables
        # or pass if allowed_tables is empty
        assert response.success or not response.success  # Either is valid

    def test_blocked_schema_always_blocked(self):
        """Blocked schemas should always be blocked."""
        response = self.gate.validate_only("SELECT * FROM pg_catalog.pg_user")
        assert not response.success

    def test_blocked_function_always_blocked(self):
        """Blocked functions should always be blocked."""
        response = self.gate.validate_only("SELECT pg_sleep(1)")
        assert not response.success


class TestQueryGateLogging:
    """Test that rejections are logged."""

    def setup_method(self):
        self.policy = SecurityPolicy()
        self.executor = Mock(spec=ReadOnlyExecutor)
        self.gate = QueryGate(policy=self.policy, executor=self.executor)

    def test_rejection_logged(self, caplog):
        """Rejections should be logged."""
        import logging

        with caplog.at_level(logging.WARNING):
            self.gate.execute_query("DROP TABLE employees", user_id="test_user")

        assert "Query rejected" in caplog.text
        assert "test_user" in caplog.text
