"""
Tests for QueryGate Read-Only Executor.

Tests the read-only database connection and execution.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock

from querygate.readonly import ReadOnlyExecutor, DatabaseConfig
from querygate.models import ExecutionResult


class TestDatabaseConfig:
    """Test database configuration."""

    def test_default_config(self):
        """Default config should have correct values."""
        config = DatabaseConfig()
        assert config.host == "localhost"
        assert config.port == 5432
        assert config.database == "postgres"
        assert config.user == "querygate_reader"
        assert config.connect_timeout == 10
        assert "default_transaction_readonly=on" in config.options

    def test_custom_config(self):
        """Custom config should override defaults."""
        config = DatabaseConfig(
            host="remote-host",
            port=5433,
            database="mydb",
            user="reader",
            password="secret",
        )
        assert config.host == "remote-host"
        assert config.port == 5433
        assert config.database == "mydb"
        assert config.user == "reader"
        assert config.password == "secret"

    def test_readonly_option_always_set(self):
        """Read-only option should be set by default."""
        config = DatabaseConfig()
        assert "default_transaction_readonly=on" in config.options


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
        self.executor = ReadOnlyExecutor(self.config)

    @patch("querygate.readonly.psycopg")
    def test_execute_success(self, mock_psycopg):
        """Successful execution should return results."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.description = [("id",), ("name",)]
        mock_cursor.fetchall.return_value = [(1, "John"), (2, "Jane")]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_psycopg.connect.return_value = mock_conn

        result = self.executor.execute("SELECT * FROM employees")

        assert result.success
        assert result.row_count == 2
        assert len(result.rows) == 2
        assert result.execution_time_ms >= 0

    @patch("querygate.readonly.psycopg")
    def test_execute_failure(self, mock_psycopg):
        """Execution failure should return error result."""
        mock_psycopg.connect.side_effect = Exception("Connection refused")

        result = self.executor.execute("SELECT * FROM employees")

        assert not result.success
        assert result.error is not None
        assert "Connection refused" in result.error

    @patch("querygate.readonly.psycopg")
    def test_execute_returns_columns(self, mock_psycopg):
        """Execution should return column names."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.description = [("id",), ("name",)]
        mock_cursor.fetchall.return_value = [(1, "John")]
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_psycopg.connect.return_value = mock_conn

        result = self.executor.execute("SELECT id, name FROM employees")

        assert result.success
        assert result.columns == ["id", "name"]

    @patch("querygate.readonly.psycopg")
    def test_execute_empty_result(self, mock_psycopg):
        """Empty result should be handled."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.description = [("count",)]
        mock_cursor.fetchall.return_value = []
        mock_conn.cursor.return_value.__enter__ = Mock(return_value=mock_cursor)
        mock_conn.cursor.return_value.__exit__ = Mock(return_value=False)
        mock_psycopg.connect.return_value = mock_conn

        result = self.executor.execute("SELECT COUNT(*) FROM employees WHERE id = 999")

        assert result.success
        assert result.row_count == 0
        assert len(result.rows) == 0


class TestReadOnlyExecutorConnection:
    """Test database connection handling."""

    def setup_method(self):
        self.config = DatabaseConfig()
        self.executor = ReadOnlyExecutor(self.config)

    @patch("querygate.readonly.psycopg")
    def test_get_connection(self, mock_psycopg):
        """Should create connection with correct parameters."""
        mock_conn = MagicMock()
        mock_psycopg.connect.return_value = mock_conn

        conn = self.executor._get_connection()

        mock_psycopg.connect.assert_called_once_with(
            host=self.config.host,
            port=self.config.port,
            dbname=self.config.database,
            user=self.config.user,
            password=self.config.password,
            connect_timeout=self.config.connect_timeout,
            options=self.config.options,
        )
        assert conn == mock_conn

    @patch("querygate.readonly.psycopg")
    def test_get_connection_failure(self, mock_psycopg):
        """Should raise ConnectionError on failure."""
        mock_psycopg.connect.side_effect = Exception("Connection refused")

        with pytest.raises(Exception):
            self.executor._get_connection()

    @patch("querygate.readonly.psycopg")
    def test_test_connection_success(self, mock_psycopg):
        """test_connection should return True on success."""
        mock_conn = MagicMock()
        mock_psycopg.connect.return_value = mock_conn

        assert self.executor.test_connection() is True
        mock_conn.close.assert_called_once()

    @patch("querygate.readonly.psycopg")
    def test_test_connection_failure(self, mock_psycopg):
        """test_connection should return False on failure."""
        mock_psycopg.connect.side_effect = Exception("Connection refused")

        assert self.executor.test_connection() is False
