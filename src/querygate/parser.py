"""
QueryGate SQL Parser.

Converts SQL strings into ASTs using sqlglot.
Rejects malformed SQL immediately.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

from .exceptions import SQLParseError

logger = logging.getLogger("querygate.parser")


@dataclass(frozen=True)
class ParseResult:
    """Result of SQL parsing."""

    ast: exp.Expression
    statement_type: str
    original_sql: str


def parse_sql(sql: str) -> ParseResult:
    """
    Parse a SQL string into an AST.

    Args:
        sql: The SQL string to parse.

    Returns:
        ParseResult containing the AST and metadata.

    Raises:
        SQLParseError: If the SQL cannot be parsed.
    """
    if not sql or not sql.strip():
        raise SQLParseError("Empty SQL statement.")

    sql = sql.strip()
    logger.debug("Parsing SQL: %s", sql[:100])

    try:
        ast = sqlglot.parse_one(sql, dialect="postgres")
    except sqlglot.errors.ParseError as e:
        logger.warning("Parse error for SQL '%s': %s", sql[:100], str(e)[:200])
        raise SQLParseError() from e

    statement_type = type(ast).__name__

    logger.debug("Parsed statement type: %s", statement_type)
    return ParseResult(ast=ast, statement_type=statement_type, original_sql=sql)


def parse_sql_safe(sql: str) -> ParseResult | None:
    """
    Parse SQL safely, returning None on failure instead of raising.

    Args:
        sql: The SQL string to parse.

    Returns:
        ParseResult or None if parsing failed.
    """
    try:
        return parse_sql(sql)
    except SQLParseError:
        return None


def extract_tables(ast: exp.Expression) -> list[str]:
    """
    Extract all table references from an AST.

    Args:
        ast: The SQL AST to extract tables from.

    Returns:
        List of table names found in the query.
    """
    # Collect CTE names to exclude them
    cte_names: set[str] = set()
    for node in ast.walk():
        if isinstance(node, exp.CTE):
            if node.alias:
                cte_names.add(node.alias.lower())

    tables: list[str] = []
    for node in ast.walk():
        if isinstance(node, exp.Table):
            table_name = node.name
            if table_name and table_name.lower() not in cte_names:
                tables.append(table_name)
    return list(set(tables))


def extract_schemas(ast: exp.Expression) -> list[str]:
    """
    Extract all schema references from an AST.

    Args:
        ast: The SQL AST to extract schemas from.

    Returns:
        List of schema names found in the query.
    """
    schemas: list[str] = []
    for node in ast.walk():
        if isinstance(node, exp.Table):
            db = node.db
            if db:
                schemas.append(db)
    return list(set(schemas))


def extract_functions(ast: exp.Expression) -> list[str]:
    """
    Extract all function calls from an AST.

    Args:
        ast: The SQL AST to extract functions from.

    Returns:
        List of function names found in the query.
    """
    functions: list[str] = []
    for node in ast.walk():
        if isinstance(node, exp.Anonymous):
            func_name = node.name
            if func_name:
                functions.append(func_name.lower())
        elif isinstance(node, exp.Func):
            func_name = node.__class__.__name__
            functions.append(func_name.lower())
    return list(set(functions))
