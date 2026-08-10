"""
QueryGate Basic Usage Example.

Demonstrates core QueryGate functionality.
"""

from querygate import (
    ASTValidator,
    QueryGateMiddleware,
    SecurityPolicy,
    ValidationCache,
)


def main():
    """Run basic usage examples."""
    print("=" * 60)
    print("QueryGate Basic Usage Examples")
    print("=" * 60)

    # 1. Create a policy
    policy = SecurityPolicy(
        allowed_tables=["employees", "departments", "sales"],
        blocked_functions=["pg_sleep", "pg_read_file"],
    )

    # 2. Create validator
    validator = ASTValidator(policy)

    # 3. Test valid queries
    print("\n1. Valid Queries:")
    valid_queries = [
        "SELECT * FROM employees",
        "SELECT id, name FROM employees WHERE id = 1",
        "SELECT e.name, d.name FROM employees e JOIN departments d ON e.dept_id = d.id",
    ]

    for sql in valid_queries:
        result = validator.validate(sql)
        status = "✓" if result.is_valid else "✗"
        print(f"  {status} {sql[:50]}...")

    # 4. Test invalid queries
    print("\n2. Invalid Queries:")
    invalid_queries = [
        "DROP TABLE employees",
        "DELETE FROM employees",
        "SELECT * FROM pg_shadow",
        "SELECT pg_sleep(10)",
    ]

    for sql in invalid_queries:
        result = validator.validate(sql)
        status = "✓" if result.is_valid else "✗"
        print(f"  {status} {sql[:50]}...")
        if not result.is_valid:
            print(f"      Reason: {result.violations[0].message}")

    # 5. Cache demonstration
    print("\n3. Cache Demo:")
    cache = ValidationCache(max_size=100, ttl_seconds=60.0)

    sql = "SELECT * FROM employees"
    result = validator.validate(sql)
    cache.set(sql, result)

    cached = cache.get(sql)
    print(f"  Cache hit: {cached is not None}")
    print(f"  Cache stats: hits={cache.stats.hits}, misses={cache.stats.misses}")

    # 6. Middleware demonstration
    print("\n4. Middleware Demo:")
    middleware = QueryGateMiddleware(policy=policy)

    response = middleware.process("SELECT * FROM employees", user_id="demo_user")
    print(f"  Valid: {response.success}")
    print(f"  Statement type: {response.validation.statement_type}")

    response = middleware.process("DROP TABLE employees", user_id="demo_user")
    print(f"  Valid: {response.success}")
    print(f"  Rejection: {response.message[:50]}...")

    print("\n" + "=" * 60)
    print("Examples complete!")


if __name__ == "__main__":
    main()
