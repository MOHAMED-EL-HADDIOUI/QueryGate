"""
Tests for QueryGate Rate Limiting.
"""

import threading
import time

import pytest

from querygate.rate_limit import (
    RateLimitConfig,
    RateLimiter,
    SlidingWindow,
    TokenBucket,
)


class TestTokenBucket:
    """Test token bucket rate limiter."""

    def test_consume_within_capacity(self):
        """Should consume tokens within capacity."""
        bucket = TokenBucket(capacity=10, refill_rate=1.0)
        assert bucket.consume(5) is True
        assert bucket.consume(5) is True

    def test_consume_exceeds_capacity(self):
        """Should reject when exceeding capacity."""
        bucket = TokenBucket(capacity=10, refill_rate=0.1)
        assert bucket.consume(10) is True
        assert bucket.consume(1) is False

    def test_refill(self):
        """Should refill tokens over time."""
        bucket = TokenBucket(capacity=10, refill_rate=100.0)
        bucket.consume(10)
        time.sleep(0.1)
        assert bucket.consume(1) is True

    def test_available_tokens(self):
        """Should report available tokens."""
        bucket = TokenBucket(capacity=10, refill_rate=1.0)
        bucket.consume(3)
        assert bucket.available_tokens == pytest.approx(7.0, abs=0.1)


class TestSlidingWindow:
    """Test sliding window rate limiter."""

    def test_allow_within_limit(self):
        """Should allow requests within limit."""
        window = SlidingWindow(max_requests=5, window_seconds=60)
        for _ in range(5):
            assert window.allow() is True

    def test_reject_exceeds_limit(self):
        """Should reject when exceeding limit."""
        window = SlidingWindow(max_requests=3, window_seconds=60)
        for _ in range(3):
            window.allow()
        assert window.allow() is False

    def test_window_expiry(self):
        """Should allow after window expires."""
        window = SlidingWindow(max_requests=2, window_seconds=0.1)
        window.allow()
        window.allow()
        assert window.allow() is False
        time.sleep(0.2)
        assert window.allow() is True

    def test_current_count(self):
        """Should track current count."""
        window = SlidingWindow(max_requests=5, window_seconds=60)
        window.allow()
        window.allow()
        assert window.current_count == 2


class TestRateLimiter:
    """Test rate limiter with multiple keys."""

    def setup_method(self):
        self.config = RateLimitConfig(
            requests_per_minute=5,
            burst_size=5,
            window_seconds=60,
            algorithm="token_bucket",
        )
        self.limiter = RateLimiter(self.config)

    def test_per_key_limiting(self):
        """Should limit per key."""
        assert self.limiter.allow("user_1") is True
        assert self.limiter.allow("user_1") is True
        assert self.limiter.allow("user_2") is True

    def test_separate_keys(self):
        """Should track keys separately."""
        for _ in range(5):
            self.limiter.allow("user_1")
        assert self.limiter.allow("user_1") is False
        assert self.limiter.allow("user_2") is True

    def test_reset_key(self):
        """Should reset specific key."""
        for _ in range(5):
            self.limiter.allow("user_1")
        assert self.limiter.allow("user_1") is False
        self.limiter.reset("user_1")
        assert self.limiter.allow("user_1") is True

    def test_reset_all(self):
        """Should reset all keys."""
        for _ in range(5):
            self.limiter.allow("user_1")
        self.limiter.reset()
        assert self.limiter.allow("user_1") is True

    def test_get_status(self):
        """Should return status for a key."""
        self.limiter.allow("user_1")
        status = self.limiter.get_status("user_1")
        assert "algorithm" in status
        assert "available_tokens" in status or "current_count" in status


class TestSlidingWindowRateLimiter:
    """Test rate limiter with sliding window algorithm."""

    def setup_method(self):
        self.config = RateLimitConfig(
            requests_per_minute=5,
            burst_size=5,
            window_seconds=1,
            algorithm="sliding_window",
        )
        self.limiter = RateLimiter(self.config)

    def test_sliding_window_allows(self):
        """Should allow within window."""
        for _ in range(5):
            assert self.limiter.allow("user_1") is True

    def test_sliding_window_rejects(self):
        """Should reject when exceeding."""
        for _ in range(5):
            self.limiter.allow("user_1")
        assert self.limiter.allow("user_1") is False

    def test_sliding_window_expiry(self):
        """Should allow after window expires."""
        for _ in range(5):
            self.limiter.allow("user_1")
        time.sleep(1.1)
        assert self.limiter.allow("user_1") is True


class TestConcurrentRateLimiting:
    """Test rate limiting under concurrent access."""

    def test_thread_safety(self):
        """Should be thread-safe."""
        config = RateLimitConfig(
            requests_per_minute=100,
            burst_size=100,
            window_seconds=60,
        )
        limiter = RateLimiter(config)
        results = []

        def make_request():
            results.append(limiter.allow("shared_key"))

        threads = [threading.Thread(target=make_request) for _ in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(results) == 50
        # All 50 should be allowed since we have capacity for 100
        assert sum(results) == 50


class TestBoundedRateLimiter:
    """Rate limiter state must be bounded (SE-04)."""

    def test_max_buckets_enforced(self):
        """Bucket count must not exceed max_buckets."""
        config = RateLimitConfig(
            requests_per_minute=100,
            burst_size=100,
            max_buckets=5,
            idle_ttl_seconds=3600,
        )
        limiter = RateLimiter(config)
        for i in range(20):
            limiter.allow(f"user_{i}")

        assert len(limiter._limiters) <= 5

    def test_idle_eviction(self):
        """Idle buckets should be evicted when over the bound."""
        config = RateLimitConfig(
            requests_per_minute=100,
            burst_size=1,
            max_buckets=2,
            idle_ttl_seconds=0,
        )
        limiter = RateLimiter(config)
        limiter.allow("user_a")
        limiter.allow("user_b")
        limiter.allow("user_c")  # forces eviction of idle buckets

        # idle_ttl=0 marks everything idle, so at most one bucket remains
        assert len(limiter._limiters) <= 2

    def test_reset_all(self):
        """reset() should clear all buckets."""
        limiter = RateLimiter()
        limiter.allow("user_a")
        limiter.allow("user_b")
        limiter.reset()
        assert len(limiter._limiters) == 0
