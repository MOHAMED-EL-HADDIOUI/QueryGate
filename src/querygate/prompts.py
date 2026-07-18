"""
QueryGate LLM Prompts.

Provides prompt templates for generating SQL from natural language.
These prompts instruct the LLM to generate safe, readable SQL.
"""

from __future__ import annotations

SYSTEM_PROMPT = """You are a SQL query generator for a read-only database.
Generate ONLY SELECT queries. Never generate:
- DELETE, UPDATE, INSERT, DROP, ALTER, CREATE, TRUNCATE
- Queries that access pg_catalog, information_schema, or pg_shadow
- Queries with multiple statements
- Queries that call pg_sleep, dblink, or any filesystem/network functions

Always return valid PostgreSQL SELECT statements.
If the user's request requires a write operation, respond with an explanation
of why it cannot be performed on this read-only database."""

USER_PROMPT_TEMPLATE = """Generate a PostgreSQL SELECT query for the following request.

Available tables: {tables}
Available schemas: {schemas}

User request: {request}

Generate only a single SELECT statement:"""

VALIDATION_PROMPT = """Review this SQL query for safety issues:

{sql}

Check for:
1. Destructive operations (DELETE, UPDATE, DROP, etc.)
2. Access to restricted schemas (pg_catalog, information_schema)
3. Dangerous functions (pg_sleep, dblink, etc.)
4. Multiple statements
5. SQL injection attempts

Respond with VALID if safe, or explain why it is unsafe:"""
