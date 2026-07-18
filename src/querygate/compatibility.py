"""
QueryGate Database Compatibility Layer.

Provides database-specific adapters for PostgreSQL, SQLite, and DuckDB.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class DatabaseAdapterConfig:
    """Configuration for a database adapter."""

    dialect: str
    host: str = "localhost"
    port: int = 5432
    database: str = ""
    user: str = ""
    password: str = ""
    options: dict[str, Any] | None = None


class DatabaseAdapter(ABC):
    """
    Abstract base class for database adapters.

    Provides database-specific behavior isolated behind a common interface.
    """

    def __init__(self, config: DatabaseAdapterConfig) -> None:
        self._config = config

    @property
    @abstractmethod
    def dialect(self) -> str:
        """Return the SQL dialect name."""
        ...

    @abstractmethod
    def get_connection_string(self) -> str:
        """Return a connection string for the database."""
        ...

    @abstractmethod
    def get_readonly_options(self) -> str:
        """Return connection options for read-only access."""
        ...

    @abstractmethod
    def supports_explain(self) -> bool:
        """Check if the database supports EXPLAIN."""
        ...

    @abstractmethod
    def sanitize_sql(self, sql: str) -> str:
        """Apply database-specific SQL sanitization."""
        ...

    def get_system_tables(self) -> list[str]:
        """Return list of system tables to block."""
        return []

    def get_system_schemas(self) -> list[str]:
        """Return list of system schemas to block."""
        return []

    def get_blocked_functions(self) -> list[str]:
        """Return list of database-specific blocked functions."""
        return []


class PostgreSQLAdapter(DatabaseAdapter):
    """
    PostgreSQL database adapter.

    Provides PostgreSQL-specific behavior and system table blocking.
    """

    @property
    def dialect(self) -> str:
        return "postgres"

    def get_connection_string(self) -> str:
        return (
            f"postgresql://{self._config.user}:{self._config.password}"
            f"@{self._config.host}:{self._config.port}/{self._config.database}"
        )

    def get_readonly_options(self) -> str:
        return "-c default_transaction_readonly=on"

    def supports_explain(self) -> bool:
        return True

    def sanitize_sql(self, sql: str) -> str:
        return sql.strip()

    def get_system_tables(self) -> list[str]:
        return [
            "pg_authid",
            "pg_shadow",
            "pg_user",
            "pg_group",
            "pg_hba_file",
            "pg_roles",
            "pg_db_role_setting",
            "pg_settings",
            "pg_stat_activity",
            "pg_backend_pid",
        ]

    def get_system_schemas(self) -> list[str]:
        return [
            "pg_catalog",
            "information_schema",
            "pg_toast",
        ]

    def get_blocked_functions(self) -> list[str]:
        return [
            "pg_sleep",
            "pg_read_file",
            "pg_write_file",
            "lo_import",
            "lo_export",
            "dblink",
            "pg_ls_dir",
            "pg_read_binary_file",
            "pg_write_binary_file",
            "pg_notify",
            "pg_advisory_lock",
            "pg_advisory_unlock",
            "pg_backend_pid",
            "pg_terminate_backend",
            "pg_cancel_backend",
        ]


class SQLiteAdapter(DatabaseAdapter):
    """
    SQLite database adapter.

    Provides SQLite-specific behavior.
    """

    @property
    def dialect(self) -> str:
        return "sqlite"

    def get_connection_string(self) -> str:
        return f"file:{self._config.database}"

    def get_readonly_options(self) -> str:
        return "mode=ro"

    def supports_explain(self) -> bool:
        return True

    def sanitize_sql(self, sql: str) -> str:
        return sql.strip()

    def get_system_tables(self) -> list[str]:
        return [
            "sqlite_master",
            "sqlite_sequence",
            "sqlite_stat1",
            "sqlite_stat3",
        ]

    def get_system_schemas(self) -> list[str]:
        return []

    def get_blocked_functions(self) -> list[str]:
        return [
            "load_extension",
            "readfile",
            "writefile",
        ]


class DuckDBAdapter(DatabaseAdapter):
    """
    DuckDB database adapter.

    Provides DuckDB-specific behavior.
    """

    @property
    def dialect(self) -> str:
        return "duckdb"

    def get_connection_string(self) -> str:
        if self._config.database == ":memory:":
            return ":memory:"
        return f"duckdb://{self._config.database}"

    def get_readonly_options(self) -> str:
        return ""

    def supports_explain(self) -> bool:
        return True

    def sanitize_sql(self, sql: str) -> str:
        return sql.strip()

    def get_system_tables(self) -> list[str]:
        return [
            "information_schema.schemata",
            "information_schema.tables",
            "information_schema.columns",
        ]

    def get_system_schemas(self) -> list[str]:
        return [
            "information_schema",
            "pg_catalog",
        ]

    def get_blocked_functions(self) -> list[str]:
        return [
            "read_blob",
            "read_csv",
            "read_parquet",
        ]


# Adapter registry
_ADAPTERS: dict[str, type[DatabaseAdapter]] = {
    "postgres": PostgreSQLAdapter,
    "postgresql": PostgreSQLAdapter,
    "sqlite": SQLiteAdapter,
    "duckdb": DuckDBAdapter,
}


def get_adapter(dialect: str, config: DatabaseAdapterConfig | None = None) -> DatabaseAdapter:
    """
    Get a database adapter for the specified dialect.

    Args:
        dialect: Database dialect name.
        config: Optional adapter configuration.

    Returns:
        DatabaseAdapter instance.

    Raises:
        ValueError: If dialect is not supported.
    """
    adapter_class = _ADAPTERS.get(dialect.lower())
    if adapter_class is None:
        supported = ", ".join(_ADAPTERS.keys())
        raise ValueError(f"Unsupported dialect: {dialect}. Supported: {supported}")

    if config is None:
        config = DatabaseAdapterConfig(dialect=dialect)

    return adapter_class(config)


def get_supported_dialects() -> list[str]:
    """Return list of supported database dialects."""
    return list(set(_ADAPTERS.keys()))
