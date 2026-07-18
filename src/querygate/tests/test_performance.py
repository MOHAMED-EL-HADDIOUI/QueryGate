"""
Tests for QueryGate Performance.
"""

import pytest
import time
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed

from querygate.validator import ASTValidator
from querygate.cache import ValidationCache, sql_hash
from querygate.policies import SecurityPolicy


class TestValidationPerformance:
    """Test validation performance."""

    def setup_method(self):
        self.policy = SecurityPolicy()
        self.validator = ASTValidator(self.policy)

    def test_parse_time(self):
        """Measure SQL parse time."""
        sql = "SELECT * FROM employees WHERE id = 1"
        times = []
        for _ in range(100):
            start = time.perf_counter()
            self.validator.validate(sql)
            times.append(time.perf_counter() - start)

        avg_ms = statistics.mean(times) * 1000
        p95_ms = sorted(times)[int(len(times) * 0.95)] * 1000
        assert avg_ms < 50  # Should be under 50ms average
        assert p95_ms < 100  # P95 under 100ms

    def test_complex_query_performance(self):
        """Measure performance on complex queries."""
        sql = """
            SELECT e.id, e.name, d.name as dept_name, COUNT(*) as emp_count
            FROM employees e
            JOIN departments d ON e.dept_id = d.id
            WHERE e.salary > 50000
            GROUP BY e.id, e.name, d.name
            HAVING COUNT(*) > 5
            ORDER BY emp_count DESC
            LIMIT 100
        """
        times = []
        for _ in range(50):
            start = time.perf_counter()
            self.validator.validate(sql)
            times.append(time.perf_counter() - start)

        avg_ms = statistics.mean(times) * 1000
        assert avg_ms < 100  # Should be under 100ms average


class TestCachePerformance:
    """Test cache performance."""

    def setup_method(self):
        self.cache = ValidationCache(max_size=1000, ttl_seconds=300.0)
        self.validator = ASTValidator(SecurityPolicy())

    def test_cache_lookup_time(self):
        """Measure cache lookup time."""
        from querygate.models import SQLValidationResult, ValidationStatus

        sql = "SELECT * FROM employees"
        result = SQLValidationResult(status=ValidationStatus.PASS, sql=sql)
        self.cache.set(sql, result)

        times = []
        for _ in range(1000):
            start = time.perf_counter()
            self.cache.get(sql)
            times.append(time.perf_counter() - start)

        avg_ms = statistics.mean(times) * 1000
        assert avg_ms < 1  # Should be under 1ms

    def test_cache_speedup(self):
        """Measure cache speedup vs validation."""
        from querygate.models import SQLValidationResult, ValidationStatus

        sql = "SELECT * FROM employees"
        result = SQLValidationResult(status=ValidationStatus.PASS, sql=sql)

        # Validation time
        val_start = time.perf_counter()
        for _ in range(100):
            self.validator.validate(sql)
        validation_time = time.perf_counter() - val_start

        # Cache time
        self.cache.set(sql, result)
        cache_start = time.perf_counter()
        for _ in range(100):
            self.cache.get(sql)
        cache_time = time.perf_counter() - cache_start

        speedup = validation_time / cache_time if cache_time > 0 else float("inf")
        assert speedup > 10  # Cache should be at least 10x faster


class TestConcurrencyPerformance:
    """Test performance under concurrent load."""

    def test_concurrent_validation(self):
        """Measure validation under concurrent access."""
        policy = SecurityPolicy()
        validator = ASTValidator(policy)
        sql = "SELECT * FROM employees"

        def validate():
            return validator.validate(sql)

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(validate) for _ in range(100)]
            results = list(as_completed(futures))

        assert len(results) == 100
        for future in results:
            result = future.result()
            assert result.is_valid

    def test_concurrent_cache_access(self):
        """Measure cache under concurrent access."""
        cache = ValidationCache(max_size=1000, ttl_seconds=300.0)
        from querygate.models import SQLValidationResult, ValidationStatus

        sql = "SELECT * FROM employees"
        result = SQLValidationResult(status=ValidationStatus.PASS, sql=sql)
        cache.set(sql, result)

        def access_cache():
            return cache.get(sql)

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(access_cache) for _ in range(100)]
            results = list(as_completed(futures))

        assert len(results) == 100
        for future in results:
            assert future.result() is not None


class TestMemoryPerformance:
    """Test memory usage."""

    def test_cache_memory_usage(self):
        """Cache should not grow unbounded."""
        cache = ValidationCache(max_size=100, ttl_seconds=300.0)
        from querygate.models import SQLValidationResult, ValidationStatus

        for i in range(200):
            sql = f"SELECT {i} FROM employees"
            result = SQLValidationResult(status=ValidationStatus.PASS, sql=sql)
            cache.set(sql, result)

        assert cache.size == 100  # Should be capped at max_size

    def test_large_batch_memory(self):
        """Should handle large batch without excessive memory."""
        validator = ASTValidator(SecurityPolicy())
        sqls = [f"SELECT * FROM employees WHERE id = {i}" for i in range(1000)]

        start = time.perf_counter()
        for sql in sqls:
            validator.validate(sql)
        elapsed = time.perf_counter() - start

        # Should complete within reasonable time
        assert elapsed < 10  # Under 10 seconds for 1000 validations
