"""
QueryGate LangChain Demo.

Demonstrates LangChain integration.
"""

from querygate.integrations import QueryGateSQLTool
from querygate import SecurityPolicy


def main():
    """Run LangChain integration demo."""
    print("=" * 60)
    print("QueryGate LangChain Integration Demo")
    print("=" * 60)

    # 1. Create tool
    policy = SecurityPolicy(
        allowed_tables=["employees", "departments"],
        blocked_functions=["pg_sleep"],
    )
    tool = QueryGateSQLTool(policy=policy)

    # 2. Test valid query
    print("\n1. Valid Query:")
    result = tool.run("SELECT * FROM employees")
    print(f"  Result: {result}")

    # 3. Test invalid query
    print("\n2. Invalid Query:")
    result = tool.run("DROP TABLE employees")
    print(f"  Result: {result}")

    # 4. Show tool properties
    print("\n3. Tool Properties:")
    print(f"  Name: {tool.name}")
    print(f"  Description: {tool.description}")

    print("\n" + "=" * 60)
    print("Demo complete!")


if __name__ == "__main__":
    main()
