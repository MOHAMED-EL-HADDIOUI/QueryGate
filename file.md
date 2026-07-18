6️⃣ Guardrails — "QueryGate"
Text-to-SQL that blocks destructive queries before they run
Converts natural language to SQL, but every generated statement is parsed into an AST and checked against an allowlist before execution. DROP, DELETE, and unscoped UPDATE never reach the database. A read-only DB role sits underneath as a second layer.

Stack: Python, sqlglot for AST validation, Postgres read-only role, adversarial-prompt test suite
Key features: AST-level (not regex) validation, read-only role as defense-in-depth, adversarial test cases, clear rejection messages
Why it matters: text-to-SQL is easy to demo and easy to get catastrophically wrong — this shows you designed for the failure mode