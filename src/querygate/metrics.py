"""
QueryGate Prometheus Metrics.

Provides metrics collection for monitoring and alerting.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Generator
from threading import Lock


@dataclass
class Counter:
    """Simple counter metric."""

    name: str
    description: str = ""
    value: float = 0.0
    labels: dict[str, str] = field(default_factory=dict)

    def inc(self, value: float = 1.0) -> None:
        """Increment counter."""
        self.value += value

    def reset(self) -> None:
        """Reset counter to zero."""
        self.value = 0.0


@dataclass
class Histogram:
    """Simple histogram metric for latency tracking."""

    name: str
    description: str = ""
    buckets: list[float] = field(default_factory=list)
    _values: list[float] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock)

    def observe(self, value: float) -> None:
        """Record a value."""
        with self._lock:
            self._values.append(value)

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._values)

    @property
    def sum(self) -> float:
        with self._lock:
            return sum(self._values)

    @property
    def mean(self) -> float:
        with self._lock:
            return sum(self._values) / len(self._values) if self._values else 0.0

    def percentile(self, p: float) -> float:
        """Calculate percentile."""
        with self._lock:
            if not self._values:
                return 0.0
            sorted_values = sorted(self._values)
            index = int(len(sorted_values) * p / 100)
            return sorted_values[min(index, len(sorted_values) - 1)]

    @property
    def p50(self) -> float:
        return self.percentile(50)

    @property
    def p95(self) -> float:
        return self.percentile(95)

    @property
    def p99(self) -> float:
        return self.percentile(99)


class MetricsCollector:
    """
    Collects and exposes QueryGate metrics.

    Provides Prometheus-compatible metrics for monitoring.
    All metrics are thread-safe.

    Example:
        collector = MetricsCollector()
        collector.requests_total.inc()
        with collector.validation_latency.track():
            validate(sql)
        metrics = collector.get_metrics()
    """

    def __init__(self, prefix: str = "querygate") -> None:
        self._prefix = prefix
        self._lock = Lock()

        # Request metrics
        self.requests_total = Counter(
            name=f"{prefix}_requests_total",
            description="Total number of requests",
        )
        self.allowed_total = Counter(
            name=f"{prefix}_allowed_total",
            description="Total number of allowed queries",
        )
        self.rejected_total = Counter(
            name=f"{prefix}_rejected_total",
            description="Total number of rejected queries",
        )

        # Latency metrics
        self.validation_latency = Histogram(
            name=f"{prefix}_validation_latency",
            description="Validation latency in milliseconds",
        )
        self.execution_latency = Histogram(
            name=f"{prefix}_execution_latency",
            description="Execution latency in milliseconds",
        )
        self.parse_latency = Histogram(
            name=f"{prefix}_parse_latency",
            description="SQL parsing latency in milliseconds",
        )

        # Cache metrics
        self.cache_hits = Counter(
            name=f"{prefix}_cache_hits",
            description="Cache hit count",
        )
        self.cache_misses = Counter(
            name=f"{prefix}_cache_misses",
            description="Cache miss count",
        )

        # Error metrics
        self.parse_errors = Counter(
            name=f"{prefix}_parse_errors",
            description="Parse error count",
        )
        self.policy_violations = Counter(
            name=f"{prefix}_policy_violations",
            description="Policy violation count",
        )

        # Per-violation-type counters
        self._violation_counters: dict[str, Counter] = {}

    def track_violation(self, violation_type: str) -> Counter:
        """Get or create a counter for a specific violation type."""
        with self._lock:
            if violation_type not in self._violation_counters:
                self._violation_counters[violation_type] = Counter(
                    name=f"{self._prefix}_violations_{violation_type}",
                    description=f"Violations of type {violation_type}",
                )
            return self._violation_counters[violation_type]

    def get_metrics(self) -> dict[str, Any]:
        """
        Get all metrics in Prometheus-compatible format.

        Returns:
            Dictionary of metric names to values.
        """
        metrics: dict[str, Any] = {}

        # Counters
        metrics[self.requests_total.name] = self.requests_total.value
        metrics[self.allowed_total.name] = self.allowed_total.value
        metrics[self.rejected_total.name] = self.rejected_total.value
        metrics[self.cache_hits.name] = self.cache_hits.value
        metrics[self.cache_misses.name] = self.cache_misses.value
        metrics[self.parse_errors.name] = self.parse_errors.value
        metrics[self.policy_violations.name] = self.policy_violations.value

        # Histograms
        if self.validation_latency.count > 0:
            metrics[f"{self.validation_latency.name}_count"] = self.validation_latency.count
            metrics[f"{self.validation_latency.name}_sum"] = self.validation_latency.sum
            metrics[f"{self.validation_latency.name}_p50"] = self.validation_latency.p50
            metrics[f"{self.validation_latency.name}_p95"] = self.validation_latency.p95
            metrics[f"{self.validation_latency.name}_p99"] = self.validation_latency.p99

        if self.execution_latency.count > 0:
            metrics[f"{self.execution_latency.name}_count"] = self.execution_latency.count
            metrics[f"{self.execution_latency.name}_sum"] = self.execution_latency.sum
            metrics[f"{self.execution_latency.name}_p50"] = self.execution_latency.p50
            metrics[f"{self.execution_latency.name}_p95"] = self.execution_latency.p95
            metrics[f"{self.execution_latency.name}_p99"] = self.execution_latency.p99

        if self.parse_latency.count > 0:
            metrics[f"{self.parse_latency.name}_count"] = self.parse_latency.count
            metrics[f"{self.parse_latency.name}_sum"] = self.parse_latency.sum
            metrics[f"{self.parse_latency.name}_p50"] = self.parse_latency.p50
            metrics[f"{self.parse_latency.name}_p95"] = self.parse_latency.p95
            metrics[f"{self.parse_latency.name}_p99"] = self.parse_latency.p99

        # Violation counters
        with self._lock:
            for vtype, counter in self._violation_counters.items():
                metrics[counter.name] = counter.value

        return metrics

    def reset(self) -> None:
        """Reset all metrics."""
        with self._lock:
            self.requests_total.reset()
            self.allowed_total.reset()
            self.rejected_total.reset()
            self.cache_hits.reset()
            self.cache_misses.reset()
            self.parse_errors.reset()
            self.policy_violations.reset()
            self.validation_latency = Histogram(
                name=f"{self._prefix}_validation_latency",
                description="Validation latency in milliseconds",
            )
            self.execution_latency = Histogram(
                name=f"{self._prefix}_execution_latency",
                description="Execution latency in milliseconds",
            )
            self.parse_latency = Histogram(
                name=f"{self._prefix}_parse_latency",
                description="SQL parsing latency in milliseconds",
            )
            self._violation_counters.clear()


# Global metrics instance
_global_metrics: MetricsCollector | None = None
_global_lock = Lock()


def get_metrics() -> MetricsCollector:
    """Get the global metrics collector."""
    global _global_metrics
    with _global_lock:
        if _global_metrics is None:
            _global_metrics = MetricsCollector()
        return _global_metrics


@contextmanager
def track_latency(histogram: Histogram) -> Generator[None, None, None]:
    """
    Context manager to track latency in a histogram.

    Args:
        histogram: The histogram to record to.

    Yields:
        None
    """
    start = time.monotonic()
    try:
        yield
    finally:
        elapsed_ms = (time.monotonic() - start) * 1000
        histogram.observe(elapsed_ms)
