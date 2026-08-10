"""
QueryGate CLI.

Command-line interface for QueryGate operations.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from typing import Any, cast


def _output(data: Any, args: argparse.Namespace) -> None:
    """Output data in the requested format."""
    fmt = getattr(args, "format", "text") or "text"

    if fmt == "json":
        print(json.dumps(data, indent=2, default=str))
    else:
        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, list):
                    print(f"{key}:")
                    for item in value:
                        print(f"  - {item}")
                elif isinstance(value, dict):
                    print(f"{key}:")
                    for k, v in value.items():
                        print(f"  {k}: {v}")
                else:
                    print(f"{key}: {value}")
        else:
            print(data)


def _get_sql(args: argparse.Namespace) -> str | None:
    """Get SQL from file or argument."""
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            print(f"Error: File not found: {args.file}", file=sys.stderr)
            return None
    elif args.sql:
        return cast(str, args.sql)
    else:
        print("Error: Provide --sql or --file", file=sys.stderr)
        return None


def validate_command(args: argparse.Namespace) -> int:
    """Validate SQL from file or argument."""
    from ..policies import SecurityPolicy
    from ..validator import ASTValidator

    validator = ASTValidator(SecurityPolicy())

    sql = _get_sql(args)
    if sql is None:
        return 1

    start = time.perf_counter()
    result = validator.validate(sql)
    duration_ms = (time.perf_counter() - start) * 1000

    output = {
        "valid": result.is_valid,
        "sql": sql[:200],
        "statement_type": result.statement_type,
        "duration_ms": round(duration_ms, 2),
        "violations": [
            {
                "type": v.violation_type.value,
                "message": v.message,
            }
            for v in result.violations
        ],
    }

    _output(output, args)
    return 0 if result.is_valid else 1


def execute_command(args: argparse.Namespace) -> int:
    """Execute SQL after validation."""
    from ..policies import SecurityPolicy
    from ..readonly import ReadOnlyExecutor
    from ..validator import ASTValidator

    validator = ASTValidator(SecurityPolicy())

    sql = _get_sql(args)
    if sql is None:
        return 1

    result = validator.validate(sql)
    if not result.is_valid:
        print("Validation failed:", file=sys.stderr)
        for v in result.violations:
            print(f"  - {v.message}", file=sys.stderr)
        return 1

    try:
        executor = ReadOnlyExecutor()
        exec_result = executor.execute(sql)

        if exec_result.success:
            output = {
                "success": True,
                "columns": exec_result.columns,
                "rows": exec_result.rows[:100],
                "row_count": exec_result.row_count,
                "execution_time_ms": exec_result.execution_time_ms,
            }
            _output(output, args)
        else:
            print(f"Error: {exec_result.error}", file=sys.stderr)
            return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    return 0


def explain_command(args: argparse.Namespace) -> int:
    """Explain SQL query."""
    from ..explain import explain_query

    sql = _get_sql(args)
    if sql is None:
        return 1

    result = explain_query(sql)

    _output(result, args)

    if not result.get("valid", False):
        return 1
    return 0


def policy_command(args: argparse.Namespace) -> int:
    """Manage security policy."""
    from ..config import load_config
    from ..policies import get_default_policy, get_restrictive_policy

    subcmd = args.policy_action

    if subcmd == "info":
        config = load_config()
        policy = config.build_policy()

        output = {
            "allowed_tables": policy.allowed_tables,
            "blocked_tables": policy.blocked_tables,
            "allowed_schemas": policy.allowed_schemas,
            "blocked_schemas": policy.blocked_schemas,
            "blocked_functions": policy.blocked_functions,
            "allow_updates": policy.allow_updates,
            "allow_inserts": policy.allow_inserts,
            "allow_deletes": policy.allow_deletes,
            "allow_multiple_statements": policy.allow_multiple_statements,
        }
        _output(output, args)

    elif subcmd == "validate":
        sql = _get_sql(args)
        if sql is None:
            return 1

        from ..validator import ASTValidator

        config = load_config()
        policy = config.build_policy()
        validator = ASTValidator(policy)
        result = validator.validate(sql)

        output = {
            "valid": result.is_valid,
            "sql": sql[:200],
            "statement_type": result.statement_type,
            "violations": [
                {"type": v.violation_type.value, "message": v.message}
                for v in result.violations
            ],
        }
        _output(output, args)
        return 0 if result.is_valid else 1

    elif subcmd == "default":
        policy = get_default_policy()
        output = {
            "allowed_tables": policy.allowed_tables,
            "blocked_tables": policy.blocked_tables,
            "blocked_functions": policy.blocked_functions,
        }
        _output(output, args)

    elif subcmd == "restrictive":
        policy = get_restrictive_policy()
        output = {
            "allowed_tables": policy.allowed_tables,
            "blocked_tables": policy.blocked_tables,
            "blocked_functions": policy.blocked_functions,
        }
        _output(output, args)

    else:
        print(f"Unknown policy action: {subcmd}", file=sys.stderr)
        return 1

    return 0


def benchmark_command(args: argparse.Namespace) -> int:
    """Run benchmarks."""
    from ..cache import ValidationCache
    from ..policies import SecurityPolicy
    from ..validator import ASTValidator

    validator = ASTValidator(SecurityPolicy())
    cache = ValidationCache(max_size=1000, ttl_seconds=300.0)

    sqls = [
        "SELECT * FROM employees",
        "SELECT * FROM employees WHERE id = 1",
        "SELECT e.*, d.name FROM employees e JOIN departments d ON e.dept_id = d.id",
        "SELECT COUNT(*) FROM employees GROUP BY dept_id",
    ]

    iterations = args.iterations or 1000

    print(f"QueryGate Benchmark ({iterations} iterations)")
    print("=" * 50)

    # Validation benchmark
    start = time.perf_counter()
    for _ in range(iterations):
        for sql in sqls:
            validator.validate(sql)
    validation_time = time.perf_counter() - start

    queries_total = iterations * len(sqls)
    qps = queries_total / validation_time
    avg_latency_ms = (validation_time / queries_total) * 1000

    print("\nValidation:")
    print(f"  Total queries: {queries_total}")
    print(f"  Time: {validation_time:.2f}s")
    print(f"  Throughput: {qps:,.0f} queries/sec")
    print(f"  Avg latency: {avg_latency_ms:.3f}ms")

    # Cache benchmark
    from ..models import SQLValidationResult, ValidationStatus

    for sql in sqls:
        result = SQLValidationResult(status=ValidationStatus.PASS, sql=sql)
        cache.set(sql, result)

    start = time.perf_counter()
    for _ in range(iterations):
        for sql in sqls:
            cache.get(sql)
    cache_time = time.perf_counter() - start

    cache_qps = queries_total / cache_time
    cache_latency_ms = (cache_time / queries_total) * 1000

    print("\nCache:")
    print(f"  Throughput: {cache_qps:,.0f} queries/sec")
    print(f"  Avg latency: {cache_latency_ms:.3f}ms")
    print(f"  Speedup: {validation_time / cache_time:.1f}x")

    # Memory estimate
    cache_entries = cache.size
    mem_estimate_kb = cache_entries * 0.5  # rough estimate
    print("\nMemory:")
    print(f"  Cache entries: {cache_entries}")
    print(f"  Estimated usage: ~{mem_estimate_kb:.0f}KB")

    # Summary
    print(f"\n{'=' * 50}")
    print("Summary:")
    print(f"  Validation: {qps:,.0f} qps, {avg_latency_ms:.3f}ms avg")
    print(f"  Cache: {cache_qps:,.0f} qps, {cache_latency_ms:.3f}ms avg")
    print(f"  Cache hit ratio: {cache.stats.hits}/{cache.stats.hits + cache.stats.misses}")

    if args.json:
        output = {
            "iterations": iterations,
            "queries_total": queries_total,
            "validation": {
                "time_s": round(validation_time, 3),
                "qps": round(qps, 0),
                "avg_latency_ms": round(avg_latency_ms, 3),
            },
            "cache": {
                "time_s": round(cache_time, 3),
                "qps": round(cache_qps, 0),
                "avg_latency_ms": round(cache_latency_ms, 3),
                "speedup": round(validation_time / cache_time, 1),
            },
            "cache_stats": {
                "hits": cache.stats.hits,
                "misses": cache.stats.misses,
                "entries": cache_entries,
            },
        }
        print(json.dumps(output, indent=2))

    return 0


def version_command(args: argparse.Namespace) -> int:
    """Show version information."""
    import sqlglot

    from .. import __version__

    output = {
        "version": __version__,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "sqlglot": sqlglot.__version__,
    }

    _output(output, args)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="querygate",
        description="QueryGate - Safe Text-to-SQL Guardrails",
    )
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format")

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # validate
    validate_parser = subparsers.add_parser("validate", help="Validate SQL")
    validate_parser.add_argument("--sql", help="SQL string to validate")
    validate_parser.add_argument("--file", help="SQL file to validate")
    validate_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # execute
    execute_parser = subparsers.add_parser("execute", help="Execute SQL")
    execute_parser.add_argument("--sql", help="SQL string to execute")
    execute_parser.add_argument("--file", help="SQL file to execute")
    execute_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # explain
    explain_parser = subparsers.add_parser("explain", help="Explain SQL")
    explain_parser.add_argument("--sql", help="SQL string to explain")
    explain_parser.add_argument("--file", help="SQL file to explain")
    explain_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # policy
    policy_parser = subparsers.add_parser("policy", help="Manage security policy")
    policy_sub = policy_parser.add_subparsers(dest="policy_action", help="Policy action")
    policy_sub.add_parser("info", help="Show current policy")
    policy_validate = policy_sub.add_parser("validate", help="Validate SQL against current policy")
    policy_validate.add_argument("--sql", help="SQL string to validate")
    policy_validate.add_argument("--file", help="SQL file to validate")
    policy_sub.add_parser("default", help="Show default policy")
    policy_sub.add_parser("restrictive", help="Show restrictive policy")

    # benchmark
    benchmark_parser = subparsers.add_parser("benchmark", help="Run benchmarks")
    benchmark_parser.add_argument(
        "--iterations", type=int, default=1000, help="Number of iterations"
    )
    benchmark_parser.add_argument("--json", action="store_true", help="Output as JSON")

    # version
    subparsers.add_parser("version", help="Show version")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 1

    commands = {
        "validate": validate_command,
        "execute": execute_command,
        "explain": explain_command,
        "policy": policy_command,
        "benchmark": benchmark_command,
        "version": version_command,
    }

    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
