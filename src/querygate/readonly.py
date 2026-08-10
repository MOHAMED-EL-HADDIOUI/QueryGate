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

from .exceptions import ConnectionError
from .models import ExecutionResult

logger = logging.getLogger("querygate.executor")

# Upper bound for the server-side statement timeout (24 hours).
MAX_QUERY_TIMEOUT_SECONDS = 86400.0


@dataclass(frozen=True)
class DatabaseConfig:
    """Configuration for the read-only database connection."""

    host: str = "localhost"
    port: int = 5432
    database: str = "postgres"
    user: str = "querygate_reader"
    password: str = ""
    connect_timeout: int = 10
    query_timeout_seconds: float = 30.0
    max_rows: int = 1000
    options: str = "-c default_transaction_readonly=on"

    def __post_init__(self) -> None:
        if self.connect_timeout <= 0:
            raise ValueError("connect_timeout must be a positive integer")
        if not (0 < self.query_timeout_seconds <= MAX_QUERY_TIMEOUT_SECONDS):
            raise ValueError(
                f"query_timeout_seconds must be between 0 (exclusive) and "
                f"{MAX_QUERY_TIMEOUT_SECONDS} seconds"
            )
        if self.max_rows <= 0:
            raise ValueError("max_rows must be a positive integer")

    @property
    def psycopg_options(self) -> str:
        """Connection options including the enforced server-side timeout."""
        timeout_ms = int(self.query_timeout_seconds * 1000)
        parts = [self.options, f"-c statement_timeout={timeout_ms}"]
        return " ".join(part for part in parts if part)


def _is_query_canceled(e: Exception) -> bool:
    """Check whether an exception is a psycopg QueryCanceled error."""
    canceled = getattr(getattr(psycopg, "errors", None), "QueryCanceled", None)
    if canceled is None:
        return False
    try:
        return isinstance(e, canceled)
    except TypeError:
        return False


class ReadOnlyExecutor:
    """
    Executes validated SQL queries using a read-only PostgreSQL role.

    All queries are executed with:
    - A dedicated read-only database user (querygate_reader)
    - default_transaction_readonly=on
    - A server-side statement_timeout
    - A bounded result set (max_rows)
    - No admin credentials

    Example:
        executor = ReadOnlyExecutor(config)
        result = executor.execute("SELECT * FROM employees")
        if result.success:
            print(result.rows)
    """

    def __init__(self, config: DatabaseConfig | None = None) -> None:
        self.config = config or DatabaseConfig()

    def execute(self, sql: str, timeout_seconds: float | None = None) -> ExecutionResult:
        """
        Execute a validated SQL query.

        Timeout enforcement is server-side: the connection always carries
        ``statement_timeout`` derived from the configured
        ``query_timeout_seconds``, so no query can run longer than the bound
        even if the client is malicious or the timer is disabled.

        Args:
            sql: The validated SQL to execute.
            timeout_seconds: Optional per-call override. Clamped to the
                configured ``query_timeout_seconds`` upper bound.

        Returns:
            ExecutionResult with rows or error.
        """
        start_time = time.time()
        per_call_timeout_ms: int | None = None
        if timeout_seconds is not None:
            clamped = max(0.0, min(float(timeout_seconds), self.config.query_timeout_seconds))
            per_call_timeout_ms = int(clamped * 1000)

        try:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    if per_call_timeout_ms is not None:
                        cur.execute("SET statement_timeout = %s", (per_call_timeout_ms,))
                    cur.execute(sql)
                    columns = [desc[0] for desc in cur.description] if cur.description else []
                    rows: list[dict[str, Any]] = []
                    truncated = False
                    for row in cur.fetchmany(self.config.max_rows):
                        rows.append(dict(zip(columns, row)))
                    if cur.description:
                        try:
                            extra = cur.fetchone()
                            truncated = extra is not None
                        except psycopg.ProgrammingError:
                            truncated = False
                        except Exception as e:  # noqa: BLE001
                            logger.warning("Failed to check for truncated rows: %s", e)

                    execution_time_ms = (time.time() - start_time) * 1000

                    return ExecutionResult(
                        success=True,
                        columns=columns,
                        rows=rows,
                        row_count=len(rows),
                        execution_time_ms=execution_time_ms,
                        truncated=truncated,
                        max_rows=self.config.max_rows,
                    )
            finally:
                conn.close()

        except Exception as e:
            if _is_query_canceled(e):
                execution_time_ms = (time.time() - start_time) * 1000
                logger.error("Query canceled by database: %s", str(e))
                return ExecutionResult(
                    success=False,
                    error_code="timeout",
                    error="Query timed out or was canceled by the database.",
                    execution_time_ms=execution_time_ms,
                )
            execution_time_ms = (time.time() - start_time) * 1000
            error_code = self._classify_error(e)
            error_msg = f"Execution failed: {str(e)}"
            logger.error(error_msg)
            return ExecutionResult(
                success=False,
                error_code=error_code,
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
                options=self.config.psycopg_options,
            )
            return conn
        except Exception as e:
            raise ConnectionError(f"Failed to connect to database: {str(e)}") from e

    @staticmethod
    def _classify_error(e: Exception) -> str | None:
        """Classify an execution error into a stable error code."""
        name = type(e).__name__.lower()
        if "permission" in name or "access" in name:
            return "permission_denied"
        if "syntax" in name:
            return "syntax_error"
        if "timeout" in name or "cancel" in name:
            return "timeout"
        if "connection" in name:
            return "connection_error"
        return None

    def test_connection(self) -> bool:
        """Test if the database connection is working."""
        try:
            conn = self._get_connection()
            conn.close()
            return True
        except Exception:
            return False
