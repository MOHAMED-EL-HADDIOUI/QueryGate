"""
Tests for QueryGate Validation Cache.
"""

import time

import pytest

from querygate.cache import ValidationCache, normalize_sql, sql_hash
from querygate.models import (
    SecurityViolation,
    SQLValidationResult,
    ValidationStatus,
    ViolationType,
)


class TestSQLNormalization:
    """Test SQL normalization for cache keys."""

    def test_normalize_whitespace(self):
        """Different whitespace should normalize the same."""
        sql1 = "SELECT * FROM employees"
        sql2 = "SELECT  *  FROM  employees"
        sql3 = "SELECT\n*\nFROM\nemployees"
        assert normalize_sql(sql1) == normalize_sql(sql2) == normalize_sql(sql3)

    def test_normalize_case(self):
        """Different cases should normalize the same."""
        sql1 = "SELECT * FROM employees"
        sql2 = "select * from employees"
        sql3 = "Select * From Employees"
        assert normalize_sql(sql1) == normalize_sql(sql2) == normalize_sql(sql3)

    def test_normalize_trailing_semicolon(self):
        """Trailing semicolons should be removed."""
        sql1 = "SELECT * FROM employees"
        sql2 = "SELECT * FROM employees;"
        assert normalize_sql(sql1) == normalize_sql(sql2)

    def test_normalize_leading_trailing_whitespace(self):
        """Leading/trailing whitespace should be stripped."""
        sql1 = "SELECT * FROM employees"
        sql2 = "  SELECT * FROM employees  "
        assert normalize_sql(sql1) == normalize_sql(sql2)

    def test_sql_hash_consistency(self):
        """Same SQL should produce same hash."""
        sql = "SELECT * FROM employees"
        assert sql_hash(sql) == sql_hash(sql)

    def test_sql_hash_different(self):
        """Different SQL should produce different hash."""
        sql1 = "SELECT * FROM employees"
        sql2 = "SELECT * FROM departments"
        assert sql_hash(sql1) != sql_hash(sql2)


class TestValidationCache:
    """Test validation cache functionality."""

    def setup_method(self):
        self.cache = ValidationCache(max_size=10, ttl_seconds=60.0)

    def _make_valid_result(self, sql: str = "SELECT * FROM employees") -> SQLValidationResult:
        return SQLValidationResult(
            status=ValidationStatus.PASS,
            sql=sql,
            statement_type="Select",
        )

    def test_set_and_get(self):
        """Should store and retrieve cached results."""
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        self.cache.set(sql, result)
        cached = self.cache.get(sql)
        assert cached is not None
        assert cached.sql == sql

    def test_cache_hit(self):
        """Cache hit should increment hit counter."""
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        self.cache.set(sql, result)
        self.cache.get(sql)
        assert self.cache.stats.hits == 1
        assert self.cache.stats.misses == 0

    def test_cache_miss(self):
        """Cache miss should increment miss counter."""
        self.cache.get("SELECT * FROM employees")
        assert self.cache.stats.misses == 1
        assert self.cache.stats.hits == 0

    def test_hit_ratio(self):
        """Hit ratio should be calculated correctly."""
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        self.cache.set(sql, result)
        self.cache.get(sql)  # hit
        self.cache.get(sql)  # hit
        self.cache.get("SELECT 1")  # miss
        assert self.cache.stats.hit_ratio == pytest.approx(2 / 3)

    def test_only_caches_success(self):
        """Only successful validations should be cached."""
        sql = "DROP TABLE employees"
        result = SQLValidationResult(
            status=ValidationStatus.FAIL,
            sql=sql,
            violations=[SecurityViolation(violation_type=ViolationType.STATEMENT_DENIED, message="test")],
        )
        self.cache.set(sql, result)
        cached = self.cache.get(sql)
        assert cached is None

    def test_lru_eviction(self):
        """Should evict least recently used when full."""
        cache = ValidationCache(max_size=3, ttl_seconds=60.0)
        for i in range(5):
            sql = f"SELECT {i} FROM employees"
            result = self._make_valid_result(sql)
            cache.set(sql, result)

        assert cache.size == 3

    def test_ttl_expiration(self):
        """Expired entries should be removed."""
        cache = ValidationCache(max_size=10, ttl_seconds=0.1)
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        cache.set(sql, result)

        time.sleep(0.2)
        cached = cache.get(sql)
        assert cached is None
        assert cache.stats.expired == 1

    def test_invalidate(self):
        """Should remove specific entry from cache."""
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        self.cache.set(sql, result)
        assert self.cache.invalidate(sql) is True
        assert self.cache.get(sql) is None

    def test_clear(self):
        """Should clear all entries."""
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        self.cache.set(sql, result)
        self.cache.clear()
        assert self.cache.size == 0

    def test_cleanup_expired(self):
        """Should remove all expired entries."""
        cache = ValidationCache(max_size=10, ttl_seconds=0.1)
        for i in range(5):
            sql = f"SELECT {i} FROM employees"
            result = self._make_valid_result(sql)
            cache.set(sql, result)

        time.sleep(0.2)
        removed = cache.cleanup_expired()
        assert removed == 5
        assert cache.size == 0

    def test_average_lookup_time(self):
        """Should track average lookup time."""
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        self.cache.set(sql, result)

        for _ in range(10):
            self.cache.get(sql)

        avg_time = self.cache.average_lookup_time_ms
        assert avg_time >= 0

    def test_lookup_times_bounded(self):
        """Lookup-time tracking must be bounded by the stats window."""
        cache = ValidationCache(max_size=10, stats_window=5)
        sql = "SELECT * FROM employees"
        result = self._make_valid_result(sql)
        cache.set(sql, result)

        for _ in range(20):
            cache.get(sql)

        assert len(cache._lookup_times) == 5
