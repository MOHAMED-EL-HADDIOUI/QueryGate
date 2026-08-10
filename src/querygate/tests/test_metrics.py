"""
Tests for QueryGate Metrics.
"""

import pytest

from querygate.metrics import (
    Counter,
    Histogram,
    MetricsCollector,
    get_metrics,
    track_latency,
)


class TestCounter:
    """Test counter metric."""

    def test_inc(self):
        """Should increment counter."""
        counter = Counter(name="test_counter")
        counter.inc()
        assert counter.value == 1

    def test_inc_value(self):
        """Should increment by specified value."""
        counter = Counter(name="test_counter")
        counter.inc(5)
        assert counter.value == 5

    def test_reset(self):
        """Should reset counter to zero."""
        counter = Counter(name="test_counter")
        counter.inc(10)
        counter.reset()
        assert counter.value == 0


class TestHistogram:
    """Test histogram metric."""

    def test_observe(self):
        """Should record values."""
        histogram = Histogram(name="test_histogram")
        histogram.observe(10.0)
        histogram.observe(20.0)
        assert histogram.count == 2
        assert histogram.sum == 30.0

    def test_mean(self):
        """Should calculate mean."""
        histogram = Histogram(name="test_histogram")
        histogram.observe(10.0)
        histogram.observe(20.0)
        histogram.observe(30.0)
        assert histogram.mean == pytest.approx(20.0)

    def test_percentile(self):
        """Should calculate percentiles."""
        histogram = Histogram(name="test_histogram")
        for i in range(100):
            histogram.observe(float(i))
        assert histogram.p50 == pytest.approx(50.0)
        assert histogram.p95 == pytest.approx(95.0)
        assert histogram.p99 == pytest.approx(99.0)

    def test_empty_histogram(self):
        """Should handle empty histogram."""
        histogram = Histogram(name="test_histogram")
        assert histogram.count == 0
        assert histogram.mean == 0.0
        assert histogram.p50 == 0.0

    def test_bounded_sample_window(self):
        """Only the most recent sample_window observations are retained."""
        histogram = Histogram(name="test_histogram", sample_window=10)
        for i in range(100):
            histogram.observe(float(i))
        assert histogram.count == 100
        assert histogram.sum == pytest.approx(sum(range(100)))
        assert histogram.p50 >= 90.0

    def test_bucket_counts(self):
        """bucket_counts should aggregate over the retained window."""
        histogram = Histogram(name="test_histogram", buckets=[5, 10])
        for v in (1.0, 6.0, 12.0):
            histogram.observe(v)
        counts = dict(histogram.bucket_counts())
        assert counts[5.0] == 1
        assert counts[10.0] == 2
        assert counts[float("inf")] == 3

    def test_to_prometheus_text(self):
        """Should render Prometheus text exposition format."""
        collector = MetricsCollector(prefix="test")
        collector.requests_total.inc(3)
        collector.validation_latency.observe(10.0)
        text = collector.to_prometheus_text()

        assert '# HELP test_requests_total' in text
        assert '# TYPE test_requests_total counter' in text
        assert 'test_requests_total 3' in text
        assert '# TYPE test_validation_latency histogram' in text
        assert 'test_validation_latency_bucket{le="+Inf"} 1' in text
        assert 'test_validation_latency_bucket{le="10.0"} 1' in text


class TestMetricsCollector:
    """Test metrics collector."""

    def setup_method(self):
        self.collector = MetricsCollector(prefix="test")

    def test_requests_total(self):
        """Should track request count."""
        self.collector.requests_total.inc()
        self.collector.requests_total.inc()
        metrics = self.collector.get_metrics()
        assert metrics["test_requests_total"] == 2

    def test_allowed_total(self):
        """Should track allowed count."""
        self.collector.allowed_total.inc()
        metrics = self.collector.get_metrics()
        assert metrics["test_allowed_total"] == 1

    def test_rejected_total(self):
        """Should track rejected count."""
        self.collector.rejected_total.inc()
        metrics = self.collector.get_metrics()
        assert metrics["test_rejected_total"] == 1

    def test_cache_hits(self):
        """Should track cache hits."""
        self.collector.cache_hits.inc()
        metrics = self.collector.get_metrics()
        assert metrics["test_cache_hits"] == 1

    def test_cache_misses(self):
        """Should track cache misses."""
        self.collector.cache_misses.inc()
        metrics = self.collector.get_metrics()
        assert metrics["test_cache_misses"] == 1

    def test_validation_latency(self):
        """Should track validation latency."""
        self.collector.validation_latency.observe(10.0)
        self.collector.validation_latency.observe(20.0)
        metrics = self.collector.get_metrics()
        assert metrics["test_validation_latency_count"] == 2
        assert metrics["test_validation_latency_sum"] == 30.0

    def test_track_violation(self):
        """Should track violations by type."""
        counter = self.collector.track_violation("statement_denied")
        counter.inc()
        counter.inc()
        metrics = self.collector.get_metrics()
        assert metrics["test_violations_statement_denied"] == 2

    def test_reset(self):
        """Should reset all metrics."""
        self.collector.requests_total.inc()
        self.collector.allowed_total.inc()
        self.collector.reset()
        metrics = self.collector.get_metrics()
        assert metrics["test_requests_total"] == 0
        assert metrics["test_allowed_total"] == 0


class TestGlobalMetrics:
    """Test global metrics singleton."""

    def test_get_metrics(self):
        """Should return global metrics collector."""
        collector = get_metrics()
        assert isinstance(collector, MetricsCollector)

    def test_singleton(self):
        """Should return same instance."""
        collector1 = get_metrics()
        collector2 = get_metrics()
        assert collector1 is collector2


class TestTrackLatency:
    """Test latency tracking context manager."""

    def test_track_latency(self):
        """Should track latency."""
        collector = MetricsCollector()
        with track_latency(collector.validation_latency):
            pass
        assert collector.validation_latency.count == 1
        assert collector.validation_latency.sum >= 0
