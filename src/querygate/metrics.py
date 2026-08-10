"""
QueryGate Prometheus Metrics.

Provides metrics collection for monitoring and alerting.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any

# Default histogram buckets, in milliseconds. Mirrors the Prometheus default
# latency buckets scaled to milliseconds.
DEFAULT_BUCKETS_MS = [5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000]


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
    """
    Bounded histogram metric for latency tracking.

    Only the most recent ``sample_window`` observations are retained in memory
    for percentile computation; running sum and count are unbounded totals.
    """

    name: str
    description: str = ""
    buckets: list[float] = field(default_factory=lambda: list(DEFAULT_BUCKETS_MS))
    sample_window: int = 1000
    _values: deque[float] = field(default_factory=lambda: deque(maxlen=1000))
    _sum: float = 0.0
    _count: int = 0
    _lock: Lock = field(default_factory=Lock)

    def __post_init__(self) -> None:
        window = max(1, int(self.sample_window))
        self.sample_window = window
        self._values = deque(maxlen=window)
        if not self.buckets:
            self.buckets = list(DEFAULT_BUCKETS_MS)
        else:
            self.buckets = sorted(float(b) for b in self.buckets)

    def observe(self, value: float) -> None:
        """Record a value."""
        with self._lock:
            self._values.append(value)
            self._sum += value
            self._count += 1

    @property
    def count(self) -> int:
        with self._lock:
            return self._count

    @property
    def sum(self) -> float:
        with self._lock:
            return self._sum

    @property
    def mean(self) -> float:
        with self._lock:
            return self._sum / self._count if self._count else 0.0

    def percentile(self, p: float) -> float:
        """Calculate percentile over the retained sample window."""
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

    def bucket_counts(self) -> list[tuple[float, int]]:
        """Return (le, count) pairs over the retained sample window."""
        with self._lock:
            values = list(self._values)
        counts = []
        for le in self.buckets:
            counts.append((le, sum(1 for v in values if v <= le)))
        counts.append((float("inf"), len(values)))
        return counts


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
        text = collector.to_prometheus_text()
    """

    def __init__(self, prefix: str = "querygate", sample_window: int = 1000) -> None:
        self._prefix = prefix
        self._sample_window = max(1, sample_window)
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
        self.validation_latency = self._make_histogram("validation_latency")
        self.execution_latency = self._make_histogram("execution_latency")
        self.parse_latency = self._make_histogram("parse_latency")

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

    def _make_histogram(self, name: str) -> Histogram:
        """Create a histogram with the collector's sample window."""
        return Histogram(
            name=f"{self._prefix}_{name}",
            description=f"{name.replace('_', ' ')} in milliseconds",
            sample_window=self._sample_window,
        )

    def track_violation(self, violation_type: str) -> Counter:
        """Get or create a counter for a specific violation type."""
        with self._lock:
            if violation_type not in self._violation_counters:
                self._violation_counters[violation_type] = Counter(
                    name=f"{self._prefix}_violations_{violation_type}",
                    description=f"Violations of type {violation_type}",
                )
            return self._violation_counters[violation_type]

    def _counters(self) -> list[Counter]:
        """All counters including per-violation-type counters."""
        counters = [
            self.requests_total,
            self.allowed_total,
            self.rejected_total,
            self.cache_hits,
            self.cache_misses,
            self.parse_errors,
            self.policy_violations,
        ]
        with self._lock:
            counters.extend(self._violation_counters.values())
        return counters

    def get_metrics(self) -> dict[str, Any]:
        """
        Get all metrics in Prometheus-compatible format.

        Returns:
            Dictionary of metric names to values.
        """
        metrics: dict[str, Any] = {}

        # Counters
        for counter in self._counters():
            metrics[counter.name] = counter.value

        # Histograms
        for hist in (
            self.validation_latency,
            self.execution_latency,
            self.parse_latency,
        ):
            metrics[f"{hist.name}_count"] = hist.count
            metrics[f"{hist.name}_sum"] = hist.sum
            metrics[f"{hist.name}_p50"] = hist.p50
            metrics[f"{hist.name}_p95"] = hist.p95
            metrics[f"{hist.name}_p99"] = hist.p99

        return metrics

    def to_prometheus_text(self) -> str:
        """
        Render metrics in the Prometheus text exposition format.

        Returns:
            Prometheus text exposition string.
        """
        lines: list[str] = []

        for counter in self._counters():
            lines.append(f"# HELP {counter.name} {counter.description}")
            lines.append(f"# TYPE {counter.name} counter")
            lines.append(f"{counter.name} {counter.value}")

        for hist in (
            self.validation_latency,
            self.execution_latency,
            self.parse_latency,
        ):
            lines.append(f"# HELP {hist.name} {hist.description}")
            lines.append(f"# TYPE {hist.name} histogram")
            lines.append(f"{hist.name}_count {hist.count}")
            lines.append(f"{hist.name}_sum {hist.sum}")
            for le, count in hist.bucket_counts():
                if le == float("inf"):
                    lines.append(f'{hist.name}_bucket{{le="+Inf"}} {count}')
                else:
                    lines.append(f'{hist.name}_bucket{{le="{le}"}} {count}')

        return "\n".join(lines) + "\n"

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
            self.validation_latency = self._make_histogram("validation_latency")
            self.execution_latency = self._make_histogram("execution_latency")
            self.parse_latency = self._make_histogram("parse_latency")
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
