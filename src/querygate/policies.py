"""
QueryGate Security Policy Engine.

Defines configurable security policies for SQL validation.
Policies are consumed by the validator instead of hardcoding rules.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SecurityPolicy(BaseModel):
    """
    Configurable security policy for SQL validation.

    This policy defines what SQL operations are allowed, which tables/schemas
    can be accessed, and which functions are blocked. The validator consumes
    this policy instead of hardcoding rules.

    Example:
        policy = SecurityPolicy(
            allowed_tables=["employees", "departments"],
            blocked_functions=["pg_sleep", "lo_import"],
            allow_updates=False
        )
    """

    # Allowed statement types
    allowed_statements: list[str] = Field(
        default_factory=lambda: ["SELECT"],
        description="SQL statement types allowed (SELECT, WITH, EXPLAIN)",
    )

    # Table access control
    allowed_tables: list[str] = Field(
        default_factory=lambda: [
            "employees",
            "departments",
            "sales",
            "customers",
        ],
        description="Tables that can be queried. Empty list means all tables allowed.",
    )
    blocked_tables: list[str] = Field(
        default_factory=lambda: [
            "pg_authid",
            "pg_shadow",
            "pg_user",
            "pg_group",
            "pg_hba_file",
        ],
        description="Tables that are always blocked regardless of allowed_tables.",
    )

    # Schema access control
    allowed_schemas: list[str] = Field(
        default_factory=lambda: ["public", "analytics"],
        description="Database schemas that can be accessed.",
    )
    blocked_schemas: list[str] = Field(
        default_factory=lambda: [
            "pg_catalog",
            "information_schema",
            "pg_toast",
        ],
        description="Schemas that are always blocked.",
    )

    # Function blocking
    blocked_functions: list[str] = Field(
        default_factory=lambda: [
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
        ],
        description="Functions that are always blocked.",
    )

    # Statement-level controls
    allow_updates: bool = Field(
        default=False,
        description="Whether UPDATE statements are allowed (requires WHERE clause).",
    )
    allow_inserts: bool = Field(default=False, description="Whether INSERT statements are allowed.")
    allow_deletes: bool = Field(default=False, description="Whether DELETE statements are allowed.")
    allow_multiple_statements: bool = Field(
        default=False,
        description="Whether multiple statements in one query are allowed.",
    )

    # Scoped update policy (for future use)
    require_update_where: bool = Field(
        default=True,
        description="If updates are allowed, require WHERE clause.",
    )

    model_config = ConfigDict(frozen=True)

    def is_table_allowed(self, table_name: str) -> bool:
        """Check if a table is allowed by this policy (case-insensitive)."""
        table_lower = table_name.lower()
        blocked_lower = [t.lower() for t in self.blocked_tables]
        if table_lower in blocked_lower:
            return False
        if not self.allowed_tables:
            return True
        allowed_lower = [t.lower() for t in self.allowed_tables]
        return table_lower in allowed_lower

    def is_schema_allowed(self, schema_name: str) -> bool:
        """Check if a schema is allowed by this policy (case-insensitive)."""
        schema_lower = schema_name.lower()
        blocked_lower = [s.lower() for s in self.blocked_schemas]
        if schema_lower in blocked_lower:
            return False
        if not self.allowed_schemas:
            return True
        allowed_lower = [s.lower() for s in self.allowed_schemas]
        return schema_lower in allowed_lower

    def is_function_blocked(self, function_name: str) -> bool:
        """Check if a function is blocked by this policy."""
        return function_name.lower() in [f.lower() for f in self.blocked_functions]


def get_default_policy() -> SecurityPolicy:
    """Return the default security policy."""
    return SecurityPolicy()


def get_restrictive_policy() -> SecurityPolicy:
    """Return a highly restrictive policy for untrusted environments."""
    return SecurityPolicy(
        allowed_tables=[],
        blocked_tables=["pg_authid", "pg_shadow", "pg_user"],
        allowed_schemas=["public"],
        blocked_schemas=["pg_catalog", "information_schema", "pg_toast"],
        blocked_functions=[
            "pg_sleep",
            "pg_read_file",
            "pg_write_file",
            "lo_import",
            "lo_export",
            "dblink",
            "pg_ls_dir",
        ],
        allow_updates=False,
        allow_inserts=False,
        allow_deletes=False,
        allow_multiple_statements=False,
    )
