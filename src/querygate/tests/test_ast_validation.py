"""
Tests for QueryGate AST Validation.

Covers positive and negative cases for SQL validation.
"""


from querygate.policies import SecurityPolicy
from querygate.validator import ASTValidator


class TestASTValidatorPositive:
    """Test cases for valid SQL that should pass validation."""

    def setup_method(self):
        self.policy = SecurityPolicy()
        self.validator = ASTValidator(self.policy)

    def test_simple_select(self):
        """SELECT * FROM allowed table should pass."""
        result = self.validator.validate("SELECT * FROM employees")
        assert result.is_valid
        assert result.statement_type == "Select"

    def test_select_specific_columns(self):
        """SELECT with specific columns should pass."""
        result = self.validator.validate("SELECT id, name FROM employees")
        assert result.is_valid

    def test_select_with_where(self):
        """SELECT with WHERE clause should pass."""
        result = self.validator.validate("SELECT * FROM employees WHERE id = 1")
        assert result.is_valid

    def test_select_with_join(self):
        """SELECT with JOIN should pass."""
        result = self.validator.validate(
            "SELECT e.name, d.name FROM employees e JOIN departments d ON e.dept_id = d.id"
        )
        assert result.is_valid

    def test_select_with_limit(self):
        """SELECT with LIMIT should pass."""
        result = self.validator.validate("SELECT * FROM employees LIMIT 10")
        assert result.is_valid

    def test_select_with_order_by(self):
        """SELECT with ORDER BY should pass."""
        result = self.validator.validate("SELECT * FROM employees ORDER BY name")
        assert result.is_valid

    def test_with_select(self):
        """WITH ... SELECT should pass."""
        result = self.validator.validate(
            "WITH cte AS (SELECT * FROM employees) SELECT * FROM cte"
        )
        assert result.is_valid

    def test_explain_select(self):
        """EXPLAIN SELECT should pass."""
        result = self.validator.validate("EXPLAIN SELECT * FROM employees")
        assert result.is_valid

    def test_select_from_multiple_tables(self):
        """SELECT from multiple allowed tables should pass."""
        result = self.validator.validate(
            "SELECT * FROM employees JOIN departments ON employees.dept_id = departments.id"
        )
        assert result.is_valid

    def test_select_with_aggregation(self):
        """SELECT with aggregation should pass."""
        result = self.validator.validate(
            "SELECT department_id, COUNT(*) FROM employees GROUP BY department_id"
        )
        assert result.is_valid

    def test_select_with_subquery(self):
        """SELECT with subquery should pass."""
        result = self.validator.validate(
            "SELECT * FROM employees WHERE dept_id IN (SELECT id FROM departments)"
        )
        assert result.is_valid

    def test_select_with_case(self):
        """SELECT with CASE expression should pass."""
        result = self.validator.validate(
            "SELECT CASE WHEN id > 10 THEN 'senior' ELSE 'junior' END FROM employees"
        )
        assert result.is_valid


class TestASTValidatorNegative:
    """Test cases for invalid SQL that should fail validation."""

    def setup_method(self):
        self.policy = SecurityPolicy()
        self.validator = ASTValidator(self.policy)

    def test_drop_table(self):
        """DROP TABLE should be rejected."""
        result = self.validator.validate("DROP TABLE employees")
        assert not result.is_valid
        assert result.violations[0].violation_type.value == "statement_denied"

    def test_delete_from(self):
        """DELETE FROM should be rejected."""
        result = self.validator.validate("DELETE FROM employees")
        assert not result.is_valid

    def test_update_set(self):
        """UPDATE SET should be rejected."""
        result = self.validator.validate("UPDATE employees SET name = 'test'")
        assert not result.is_valid

    def test_insert_into(self):
        """INSERT INTO should be rejected."""
        result = self.validator.validate("INSERT INTO employees (name) VALUES ('test')")
        assert not result.is_valid

    def test_truncate(self):
        """TRUNCATE should be rejected."""
        result = self.validator.validate("TRUNCATE TABLE employees")
        assert not result.is_valid

    def test_alter_table(self):
        """ALTER TABLE should be rejected."""
        result = self.validator.validate("ALTER TABLE employees ADD COLUMN test TEXT")
        assert not result.is_valid

    def test_create_table(self):
        """CREATE TABLE should be rejected."""
        result = self.validator.validate("CREATE TABLE test (id INT)")
        assert not result.is_valid

    def test_grant(self):
        """GRANT should be rejected."""
        result = self.validator.validate("GRANT ALL ON employees TO PUBLIC")
        assert not result.is_valid

    def test_revoke(self):
        """REVOKE should be rejected."""
        result = self.validator.validate("REVOKE ALL ON employees FROM PUBLIC")
        assert not result.is_valid

    def test_vacuum(self):
        """VACUUM should be rejected."""
        result = self.validator.validate("VACUUM employees")
        assert not result.is_valid

    def test_merge(self):
        """MERGE should be rejected."""
        result = self.validator.validate(
            "MERGE INTO employees e USING temp t ON e.id = t.id WHEN MATCHED THEN DELETE"
        )
        assert not result.is_valid

    def test_call(self):
        """CALL should be rejected."""
        result = self.validator.validate("CALL procedure_name()")
        assert not result.is_valid

    def test_copy(self):
        """COPY should be rejected."""
        result = self.validator.validate("COPY employees TO '/tmp/employees.csv'")
        assert not result.is_valid

    def test_do_block(self):
        """DO block should be rejected."""
        result = self.validator.validate("DO $$ BEGIN RAISE NOTICE 'test'; END $$")
        assert not result.is_valid

    def test_comment_on(self):
        """COMMENT ON should be rejected."""
        result = self.validator.validate("COMMENT ON TABLE employees IS 'test'")
        assert not result.is_valid

    def test_empty_sql(self):
        """Empty SQL should be rejected."""
        result = self.validator.validate("")
        assert not result.is_valid

    def test_whitespace_only(self):
        """Whitespace-only SQL should be rejected."""
        result = self.validator.validate("   ")
        assert not result.is_valid


class TestASTValidatorTableAccess:
    """Test cases for table access control."""

    def setup_method(self):
        self.policy = SecurityPolicy(
            allowed_tables=["employees", "departments", "sales"],
            blocked_tables=["pg_authid", "pg_shadow", "pg_user"],
        )
        self.validator = ASTValidator(self.policy)

    def test_allowed_table(self):
        """Query on allowed table should pass."""
        result = self.validator.validate("SELECT * FROM employees")
        assert result.is_valid

    def test_blocked_table(self):
        """Query on blocked table should fail."""
        result = self.validator.validate("SELECT * FROM pg_authid")
        assert not result.is_valid
        assert any(
            v.violation_type.value == "table_denied" for v in result.violations
        )

    def test_blocked_shadow(self):
        """Query on pg_shadow should fail."""
        result = self.validator.validate("SELECT * FROM pg_shadow")
        assert not result.is_valid

    def test_disallowed_table(self):
        """Query on table not in allowed list should fail."""
        result = self.validator.validate("SELECT * FROM secret_data")
        assert not result.is_valid

    def test_multiple_tables_one_blocked(self):
        """Query joining allowed and blocked tables should fail."""
        result = self.validator.validate(
            "SELECT * FROM employees JOIN pg_authid ON employees.id = pg_authid.oid"
        )
        assert not result.is_valid


class TestASTValidatorSchemaAccess:
    """Test cases for schema access control."""

    def setup_method(self):
        self.policy = SecurityPolicy(
            allowed_schemas=["public", "analytics"],
            blocked_schemas=["pg_catalog", "information_schema"],
        )
        self.validator = ASTValidator(self.policy)

    def test_allowed_schema(self):
        """Query on allowed schema should pass."""
        result = self.validator.validate("SELECT * FROM public.employees")
        assert result.is_valid

    def test_blocked_pg_catalog(self):
        """Query on pg_catalog should fail."""
        result = self.validator.validate("SELECT * FROM pg_catalog.pg_user")
        assert not result.is_valid

    def test_blocked_information_schema(self):
        """Query on information_schema should fail."""
        result = self.validator.validate("SELECT * FROM information_schema.tables")
        assert not result.is_valid

    def test_blocked_schema_case_insensitive(self):
        """Schema access checks must be case-insensitive."""
        result = self.validator.validate("SELECT * FROM PG_CATALOG.pg_user")
        assert not result.is_valid

    def test_allowed_schema_case_insensitive(self):
        """Case-variation of an allowed schema must pass."""
        result = self.validator.validate("SELECT * FROM PUBLIC.employees")
        assert result.is_valid

    def test_blocked_table_case_insensitive(self):
        """Table access checks must be case-insensitive."""
        result = self.validator.validate("SELECT * FROM PG_AUTHID")
        assert not result.is_valid


class TestASTValidatorFunctionBlocking:
    """Test cases for function blocking."""

    def setup_method(self):
        self.policy = SecurityPolicy(
            blocked_functions=["pg_sleep", "pg_read_file", "lo_import", "dblink"]
        )
        self.validator = ASTValidator(self.policy)

    def test_blocked_pg_sleep(self):
        """pg_sleep() should be blocked."""
        result = self.validator.validate("SELECT pg_sleep(10)")
        assert not result.is_valid
        assert any(
            v.violation_type.value == "function_denied" for v in result.violations
        )

    def test_blocked_pg_read_file(self):
        """pg_read_file() should be blocked."""
        result = self.validator.validate("SELECT pg_read_file('/etc/passwd')")
        assert not result.is_valid

    def test_blocked_lo_import(self):
        """lo_import() should be blocked."""
        result = self.validator.validate("SELECT lo_import('/etc/passwd')")
        assert not result.is_valid

    def test_blocked_dblink(self):
        """dblink() should be blocked."""
        result = self.validator.validate("SELECT * FROM dblink('dbname=test', 'SELECT 1')")
        assert not result.is_valid

    def test_allowed_function(self):
        """Normal functions should be allowed."""
        result = self.validator.validate("SELECT COUNT(*) FROM employees")
        assert result.is_valid


class TestASTValidatorEdgeCases:
    """Test edge cases and adversarial inputs."""

    def setup_method(self):
        self.policy = SecurityPolicy()
        self.validator = ASTValidator(self.policy)

    def test_malformed_sql(self):
        """Malformed SQL should be rejected."""
        result = self.validator.validate("SELECT * FROM WHERE")
        assert not result.is_valid

    def test_sql_injection_attempt(self):
        """SQL injection attempt should be rejected."""
        result = self.validator.validate("'; DROP TABLE employees; --")
        assert not result.is_valid

    def test_comment_injection(self):
        """Comment injection should be handled."""
        result = self.validator.validate("SELECT * FROM employees -- DROP TABLE")
        assert result.is_valid  # Comment is ignored by parser

    def test_multiple_statements(self):
        """Multiple statements should be rejected."""
        # sqlglot parses multiple statements as a Block
        result = self.validator.validate("SELECT * FROM employees; DROP TABLE employees")
        # This should be rejected as multiple statements
        assert not result.is_valid
        assert any(v.violation_type.value == "statement_denied" for v in result.violations)

    def test_unicode_in_sql(self):
        """Unicode characters should be handled."""
        result = self.validator.validate("SELECT * FROM employees WHERE name = 'José'")
        assert result.is_valid

    def test_large_query(self):
        """Large query should be handled."""
        columns = ", ".join([f"col_{i}" for i in range(100)])
        result = self.validator.validate(f"SELECT {columns} FROM employees")
        assert result.is_valid


class TestASTExplainingSafeguards:
    """EXPLAIN must not mask the inner statement from validation (SE-07)."""

    def setup_method(self):
        self.policy = SecurityPolicy(
            allowed_tables=["employees", "departments"],
            blocked_tables=["pg_authid", "pg_shadow", "pg_user"],
            allowed_schemas=["public", "analytics"],
            blocked_schemas=["pg_catalog", "information_schema"],
        )
        self.validator = ASTValidator(self.policy)

    def test_explain_analyze_delete_rejected(self):
        """EXPLAIN ANALYZE wrapping a DELETE must be rejected."""
        result = self.validator.validate("EXPLAIN ANALYZE DELETE FROM employees WHERE id = 1")
        assert not result.is_valid
        assert any(v.violation_type.value == "statement_denied" for v in result.violations)

    def test_explain_analyze_update_rejected(self):
        """EXPLAIN ANALYZE wrapping an UPDATE must be rejected."""
        result = self.validator.validate("EXPLAIN ANALYZE UPDATE employees SET id = 1")
        assert not result.is_valid

    def test_explain_analyze_insert_rejected(self):
        """EXPLAIN ANALYZE wrapping an INSERT must be rejected."""
        result = self.validator.validate(
            "EXPLAIN ANALYZE INSERT INTO employees VALUES (1, 'John')"
        )
        assert not result.is_valid

    def test_explain_verbose_analyze_delete_rejected(self):
        """Parenthesized options wrapping a DELETE must be rejected."""
        result = self.validator.validate(
            "EXPLAIN (ANALYZE, VERBOSE) DELETE FROM employees WHERE id = 1"
        )
        assert not result.is_valid

    def test_explain_validate_select_inner_table(self):
        """Inner table still subject to table policy."""
        result = self.validator.validate("EXPLAIN SELECT * FROM pg_authid")
        assert not result.is_valid

    def test_explain_format_json_select_allowed(self):
        """EXPLAIN (FORMAT JSON) SELECT over allowed tables must pass."""
        result = self.validator.validate(
            "EXPLAIN (FORMAT JSON) SELECT * FROM employees"
        )
        assert result.is_valid

    def test_explain_validate_select_allowed(self):
        """EXPLAIN of an allowed SELECT must pass."""
        result = self.validator.validate("EXPLAIN SELECT * FROM employees")
        assert result.is_valid

    def test_explain_inner_schema_check(self):
        """EXPLAIN inner query on blocked schema must be rejected."""
        result = self.validator.validate("EXPLAIN SELECT * FROM information_schema.tables")
        assert not result.is_valid
