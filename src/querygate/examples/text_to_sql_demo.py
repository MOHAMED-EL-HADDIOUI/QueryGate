"""
QueryGate Text-to-SQL Demo.

Demonstrates end-to-end text-to-sql with safety.
"""

from querygate import ASTValidator, SecurityPolicy
from querygate.integrations import OpenAISQLHelper


def main():
    """Run text-to-sql demo."""
    print("=" * 60)
    print("QueryGate Text-to-SQL Demo")
    print("=" * 60)

    # 1. Setup
    policy = SecurityPolicy(
        allowed_tables=["employees", "departments", "sales"],
    )
    validator = ASTValidator(policy)
    openai_helper = OpenAISQLHelper(policy=policy)

    # 2. Simulate LLM-generated SQL
    print("\n1. Simulating LLM-generated SQL:")
    generated_sqls = [
        "SELECT * FROM employees WHERE salary > 50000",
        "SELECT e.name, d.name FROM employees e JOIN departments d ON e.dept_id = d.id",
        "DELETE FROM employees",  # Should be rejected
        "SELECT * FROM pg_shadow",  # Should be rejected
    ]

    for sql in generated_sqls:
        result = validator.validate(sql)
        status = "✓ SAFE" if result.is_valid else "✗ BLOCKED"
        print(f"\n  SQL: {sql[:60]}...")
        print(f"  Status: {status}")
        if not result.is_valid:
            print(f"  Reason: {result.violations[0].message}")

    # 3. OpenAI message generation
    print("\n2. OpenAI Message Generation:")
    messages = openai_helper.create_messages(
        "Show me all employees in the sales department",
        tables=["employees", "departments", "sales"],
    )
    print(f"  System message length: {len(messages[0]['content'])} chars")
    print(f"  User message: {messages[1]['content'][:100]}...")

    # 4. Validation workflow
    print("\n3. Validation Workflow:")
    sql = "SELECT * FROM employees WHERE dept_id = 5"
    validation = openai_helper.validate_sql(sql)
    print(f"  Valid: {validation['valid']}")
    print(f"  Statement type: {validation['statement_type']}")

    print("\n" + "=" * 60)
    print("Demo complete!")


if __name__ == "__main__":
    main()
