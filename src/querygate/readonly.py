"""
QueryGate Read-Only Executor.

Executes validated SQL using a dedicated read-only PostgreSQL role.
This is the second layer of defense — even if validation is bypassed,
the database role prevents write operations.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import psycopg

from .exceptions import ConnectionError, ExecutionError
from .models import ExecutionResult

logger = logging.getLogger("querygate.executor")


@dataclass(frozen=True)
class DatabaseConfig:
    """Configuration for the read-only database connection."""

    host: str = "localhost"
    port: int = 5432
    database: str = "postgres"
    user: str = "querygate_reader"
    password: str = ""
    connect_timeout: int = 10
    options: str = "-c default_transaction_readonly=on"


class ReadOnlyExecutor:
    """
    Executes validated SQL queries using a read-only PostgreSQL role.

    All queries are executed with:
    - A dedicated read-only database user (querygate_reader)
    - default_transaction_readonly=on
    - No admin credentials

    Example:
        executor = ReadOnlyExecutor(config)
        result = executor.execute("SELECT * FROM employees")
        if result.success:
            print(result.rows)
    """

    def __init__(self, config: DatabaseConfig | None = None) -> None:
        self.config = config or DatabaseConfig()

    def execute(self, sql: str, timeout_seconds: float = 30.0) -> ExecutionResult:
        """
        Execute a validated SQL query.

        Args:
            sql: The validated SQL to execute.
            timeout_seconds: Maximum time allowed for query execution.

        Returns:
            ExecutionResult with rows or error.
        """
        start_time = time.time()

        try:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    columns = [desc[0] for desc in cur.description] if cur.description else []
                    rows = [dict(zip(columns, row)) for row in cur.fetchall()]

                    execution_time_ms = (time.time() - start_time) * 1000

                    return ExecutionResult(
                        success=True,
                        columns=columns,
                        rows=rows,
                        row_count=len(rows),
                        execution_time_ms=execution_time_ms,
                    )
            finally:
                conn.close()

        except Exception as e:
            execution_time_ms = (time.time() - start_time) * 1000
            error_msg = f"Execution failed: {str(e)}"
            logger.error(error_msg)
            return ExecutionResult(
                success=False,
                error=error_msg,
                execution_time_ms=execution_time_ms,
            )

    def _get_connection(self):
        """Get a read-only database connection."""
        try:
            conn = psycopg.connect(
                host=self.config.host,
                port=self.config.port,
                dbname=self.config.database,
                user=self.config.user,
                password=self.config.password,
                connect_timeout=self.config.connect_timeout,
                options=self.config.options,
            )
            return conn
        except Exception as e:
            raise ConnectionError(f"Failed to connect to database: {str(e)}") from e

    def test_connection(self) -> bool:
        """Test if the database connection is working."""
        try:
            conn = self._get_connection()
            conn.close()
            return True
        except Exception:
            return False
