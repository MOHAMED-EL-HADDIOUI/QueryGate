# QueryGate — Safe Text-to-SQL Guardrails

A production-grade security layer for LLM-generated SQL queries.

## System Architecture

```
Natural Language
        ↓
      LLM
        ↓
 Generated SQL
        ↓
  QueryGate
        ↓
 Safe SQL?
      /   \
    Yes    No
    ↓       ↓
 Execute   Reject
```

QueryGate sits between the LLM and the database, validating every generated SQL query using AST inspection before execution.

## Threat Model

QueryGate defends against:

1. **Destructive Operations**: DROP, DELETE, UPDATE, TRUNCATE, ALTER, CREATE
2. **Privilege Escalation**: GRANT, REVOKE, CREATE USER
3. **Data Exfiltration**: COPY to file, lo_export, dblink to external servers
4. **Denial of Service**: pg_sleep, VACUUM FULL, LOCK TABLE
5. **SQL Injection**: Multiple statements, comment injection, malformed SQL
6. **Schema/Table Access**: pg_catalog, information_schema, pg_shadow, pg_authid
7. **Dangerous Functions**: pg_read_file, pg_write_file, lo_import, dblink

## Supported SQL Statements

- `SELECT` — Basic queries
- `WITH ... SELECT` — Common Table Expressions
- `EXPLAIN SELECT` — Query plans

## Blocked SQL Statements

- `DROP` — Table/database drops
- `DELETE` — Row deletion
- `UPDATE` — Row updates (configurable for future use)
- `INSERT` — Row insertion
- `TRUNCATE` — Table truncation
- `ALTER` — Schema modification
- `CREATE` — Object creation
- `GRANT` — Permission grants
- `REVOKE` — Permission revocations
- `VACUUM` — Database maintenance
- `MERGE` — Conditional updates
- `CALL` — Procedure calls
- `COPY` — File I/O
- `DO` — Anonymous blocks
- `COMMENT` — Object comments

## Policy Engine

The `SecurityPolicy` class defines what operations are allowed:

```python
from querygate import SecurityPolicy

policy = SecurityPolicy(
    allowed_tables=["employees", "departments", "sales", "customers"],
    blocked_tables=["pg_authid", "pg_shadow"],
    allowed_schemas=["public", "analytics"],
    blocked_schemas=["pg_catalog", "information_schema"],
    blocked_functions=["pg_sleep", "pg_read_file", "lo_import"],
    allow_updates=False,
    allow_multiple_statements=False,
)
```

## AST Validation Design

QueryGate uses `sqlglot` to parse SQL into an Abstract Syntax Tree (AST). Validation happens at the AST level, not via regex or string matching.

### Validation Pipeline

1. **Parse SQL** → Convert to AST using `sqlglot.parse_one()`
2. **Validate Statement Type** → Only SELECT-like statements allowed
3. **Validate Tables** → Check against allowed/blocked tables
4. **Validate Schemas** → Check against allowed/blocked schemas
5. **Validate Functions** → Check against blocked functions
6. **Execute** → Run through read-only executor

## Read-Only Database Strategy

All queries execute through a dedicated PostgreSQL role:

```sql
CREATE ROLE querygate_reader WITH LOGIN;
GRANT CONNECT ON DATABASE mydb TO querygate_reader;
GRANT USAGE ON SCHEMA public TO querygate_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO querygate_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO querygate_reader;
```

Connection options include:
```
default_transaction_readonly=on
```

## Defense-in-Depth Rationale

QueryGate implements multiple security layers:

1. **Layer 1: AST Validation** — Validates SQL structure before execution
2. **Layer 2: Policy Engine** — Enforces configurable security policies
3. **Layer 3: Read-Only Role** — Database-level enforcement prevents writes
4. **Layer 4: Connection Isolation** — Never uses admin credentials

If any layer is bypassed, the subsequent layers provide protection.

## Extension Points for Future Write Policies

The policy engine supports scoped write operations:

```python
policy = SecurityPolicy(
    allow_updates=True,
    require_update_where=True,  # Requires WHERE clause for UPDATEs
)
```

Future extensions:
- Scoped INSERT with table/column restrictions
- DELETE with WHERE clause requirements
- Transaction-based rollbacks for safety

## Example Request/Response Flow

### Request

```json
{
  "sql": "SELECT * FROM employees WHERE department_id = 5",
  "user_id": "analyst_001"
}
```

### Response (Success)

```json
{
  "success": true,
  "validation": {
    "status": "pass",
    "sql": "SELECT * FROM employees WHERE department_id = 5",
    "statement_type": "Select",
    "violations": []
  },
  "execution": {
    "success": true,
    "columns": ["id", "name", "department_id"],
    "rows": [
      {"id": 1, "name": "John Doe", "department_id": 5},
      {"id": 2, "name": "Jane Smith", "department_id": 5}
    ],
    "row_count": 2,
    "execution_time_ms": 45.2
  }
}
```

### Response (Rejected)

```json
{
  "success": false,
  "validation": {
    "status": "fail",
    "sql": "DROP TABLE employees",
    "statement_type": "Drop",
    "violations": [
      {
        "violation_type": "statement_denied",
        "message": "Only SELECT queries are permitted. Got: Drop"
      }
    ]
  },
  "execution": null,
  "message": "Query rejected.\n\nReason:\nOnly SELECT queries are permitted."
}
```

## Security Considerations and Limitations

### What QueryGate Protects Against

- Destructive SQL operations
- Unauthorized data access
- SQL injection attacks
- Privilege escalation attempts
- Data exfiltration attempts

### Limitations

1. **SQL Complexity**: Highly complex SQL may not parse correctly
2. **Dialect Differences**: Optimized for PostgreSQL; other dialects may have edge cases
3. **Performance**: AST parsing adds latency (~5-10ms per query)
4. **New Attack Vectors**: Zero-day SQL injection patterns may bypass validation

### Recommendations

1. Always use the read-only database role
2. Monitor query logs for suspicious patterns
3. Regularly update the blocked functions list
4. Test with adversarial prompts regularly
5. Implement rate limiting at the API layer

## Installation

```bash
pip install sqlglot pydantic psycopg
```

## Quick Start

```python
from querygate import QueryGate, SecurityPolicy

# Create policy
policy = SecurityPolicy(
    allowed_tables=["employees", "departments"],
    blocked_functions=["pg_sleep", "pg_read_file"],
)

# Create gate
gate = QueryGate(policy=policy)

# Validate and execute
response = gate.execute_query("SELECT * FROM employees")

if response.success:
    print(f"Found {response.execution.row_count} rows")
else:
    print(f"Query rejected: {response.message}")
```

## Running Tests

```bash
pytest src/querygate/tests/ -v
```
