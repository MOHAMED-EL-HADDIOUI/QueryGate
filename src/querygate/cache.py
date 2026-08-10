"""
QueryGate Validation Cache.

LRU cache for validated SQL with configurable size and TTL.
Thread-safe implementation for concurrent access.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field

from .models import SQLValidationResult, ValidationStatus


def normalize_sql(sql: str) -> str:
    """
    Normalize SQL for consistent cache keys.

    Different formatting should produce the same cache key.
    Normalization: lowercase, collapse whitespace, strip trailing semicolons.

    Args:
        sql: The SQL string to normalize.

    Returns:
        Normalized SQL string.
    """
    normalized = sql.strip().lower()
    normalized = re.sub(r"\s+", " ", normalized)
    normalized = normalized.rstrip(";").strip()
    return normalized


def sql_hash(sql: str) -> str:
    """
    Generate a hash for normalized SQL.

    Args:
        sql: The SQL string to hash.

    Returns:
        Hex digest of the normalized SQL.
    """
    normalized = normalize_sql(sql)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@dataclass
class CacheEntry:
    """A single cache entry with TTL."""

    result: SQLValidationResult
    created_at: float = field(default_factory=time.monotonic)
    access_count: int = 0

    def is_expired(self, ttl_seconds: float) -> bool:
        """Check if this entry has expired."""
        return (time.monotonic() - self.created_at) > ttl_seconds

    def touch(self) -> None:
        """Update access count."""
        self.access_count += 1


@dataclass
class CacheStats:
    """Cache performance statistics."""

    hits: int = 0
    misses: int = 0
    evictions: int = 0
    expired: int = 0

    @property
    def total(self) -> int:
        return self.hits + self.misses

    @property
    def hit_ratio(self) -> float:
        return self.hits / self.total if self.total > 0 else 0.0


class ValidationCache:
    """
    Thread-safe LRU cache for SQL validation results.

    Features:
    - Configurable maximum size
    - Configurable TTL for entries
    - Thread-safe operations
    - Cache only successful validations
    - Automatic expiration of stale entries

    Example:
        cache = ValidationCache(max_size=1024, ttl_seconds=300)
        cache.set(sql, result)
        cached = cache.get(sql)
    """

    def __init__(
        self,
        max_size: int = 1024,
        ttl_seconds: float = 300.0,
        stats_window: int = 1000,
    ) -> None:
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = threading.RLock()
        self._stats = CacheStats()
        self._stats_window = max(1, stats_window)
        self._lookup_times: deque[float] = deque(maxlen=self._stats_window)

    @property
    def stats(self) -> CacheStats:
        """Get current cache statistics."""
        with self._lock:
            return CacheStats(
                hits=self._stats.hits,
                misses=self._stats.misses,
                evictions=self._stats.evictions,
                expired=self._stats.expired,
            )

    @property
    def size(self) -> int:
        """Get current cache size."""
        with self._lock:
            return len(self._cache)

    def get(self, sql: str) -> SQLValidationResult | None:
        """
        Retrieve cached validation result.

        Args:
            sql: The SQL to look up.

        Returns:
            Cached result or None if not found/expired.
        """
        start = time.monotonic()
        key = sql_hash(sql)

        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                self._stats.misses += 1
                self._lookup_times.append(time.monotonic() - start)
                return None

            if entry.is_expired(self._ttl_seconds):
                del self._cache[key]
                self._stats.expired += 1
                self._stats.misses += 1
                self._lookup_times.append(time.monotonic() - start)
                return None

            entry.touch()
            self._cache.move_to_end(key)
            self._stats.hits += 1
            self._lookup_times.append(time.monotonic() - start)
            return entry.result

    def set(self, sql: str, result: SQLValidationResult) -> None:
        """
        Cache a validation result.

        Only caches successful validations (status=PASS).

        Args:
            sql: The SQL that was validated.
            result: The validation result to cache.
        """
        if result.status != ValidationStatus.PASS:
            return

        key = sql_hash(sql)

        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                self._cache[key].result = result
                return

            if len(self._cache) >= self._max_size:
                self._cache.popitem(last=False)
                self._stats.evictions += 1

            self._cache[key] = CacheEntry(result=result)

    def invalidate(self, sql: str) -> bool:
        """
        Remove a specific SQL from cache.

        Args:
            sql: The SQL to invalidate.

        Returns:
            True if the entry was found and removed.
        """
        key = sql_hash(sql)
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
            self._stats = CacheStats()

    def cleanup_expired(self) -> int:
        """
        Remove all expired entries.

        Returns:
            Number of entries removed.
        """
        removed = 0
        with self._lock:
            expired_keys = [
                key for key, entry in self._cache.items() if entry.is_expired(self._ttl_seconds)
            ]
            for key in expired_keys:
                del self._cache[key]
                removed += 1
            self._stats.expired += removed
        return removed

    @property
    def average_lookup_time_ms(self) -> float:
        """Get average cache lookup time in milliseconds."""
        with self._lock:
            if not self._lookup_times:
                return 0.0
            return (sum(self._lookup_times) / len(self._lookup_times)) * 1000
