"""
QueryGate Rate Limiting.

Provides configurable rate limiting with token bucket and sliding window algorithms.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    requests_per_minute: int = 100
    burst_size: int = 20
    window_seconds: int = 60
    algorithm: str = "token_bucket"  # "token_bucket" or "sliding_window"
    max_buckets: int = 10000
    idle_ttl_seconds: int = 600


class TokenBucket:
    """
    Token bucket rate limiter.

    Allows burst traffic up to bucket capacity, then refills at a steady rate.
    """

    def __init__(self, capacity: int, refill_rate: float) -> None:
        self._capacity = capacity
        self._refill_rate = refill_rate
        self._tokens = float(capacity)
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()
        self.last_used = time.monotonic()

    def consume(self, tokens: int = 1) -> bool:
        """
        Try to consume tokens from the bucket.

        Args:
            tokens: Number of tokens to consume.

        Returns:
            True if tokens were consumed, False if rate limit exceeded.
        """
        with self._lock:
            self._refill()
            if self._tokens >= tokens:
                self._tokens -= tokens
                self.last_used = time.monotonic()
                return True
            return False

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self._capacity, self._tokens + elapsed * self._refill_rate)
        self._last_refill = now

    @property
    def available_tokens(self) -> float:
        """Get current available tokens."""
        with self._lock:
            self._refill()
            return self._tokens


class SlidingWindow:
    """
    Sliding window rate limiter.

    Tracks requests in a time window and enforces limits.
    """

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._requests: deque[float] = deque()
        self._lock = threading.Lock()
        self.last_used = time.monotonic()

    def allow(self) -> bool:
        """
        Check if a request is allowed.

        Returns:
            True if allowed, False if rate limit exceeded.
        """
        with self._lock:
            now = time.monotonic()
            cutoff = now - self._window_seconds

            while self._requests and self._requests[0] < cutoff:
                self._requests.popleft()

            if len(self._requests) < self._max_requests:
                self._requests.append(now)
                self.last_used = now
                return True
            return False

    @property
    def current_count(self) -> int:
        """Get current request count in window."""
        with self._lock:
            now = time.monotonic()
            cutoff = now - self._window_seconds
            while self._requests and self._requests[0] < cutoff:
                self._requests.popleft()
            return len(self._requests)


class RateLimiter:
    """
    Rate limiter supporting multiple keys (users, IPs, API keys).

    Features:
    - Per-key rate limiting
    - Token bucket algorithm (burst support)
    - Sliding window algorithm (smooth limiting)
    - Thread-safe

    Example:
        limiter = RateLimiter(config)
        if limiter.allow("user_123"):
            process_request()
        else:
            return 429
    """

    def __init__(self, config: RateLimitConfig | None = None) -> None:
        self._config = config or RateLimitConfig()
        self._limiters: dict[str, TokenBucket | SlidingWindow] = {}
        self._lock = threading.Lock()

    def _evict_idle(self, now: float) -> None:
        """
        Evict buckets so the map stays within ``max_buckets`` before a new key
        is inserted.

        Idle buckets (not used within ``idle_ttl_seconds``) are removed first;
        if the map is still over budget, the least-recently-used bucket is
        evicted. Keeps memory bounded even under high key churn.
        """
        if len(self._limiters) < self._config.max_buckets:
            return
        target = max(1, self._config.max_buckets - 1)
        if len(self._limiters) <= target:
            return
        idle_keys = [
            key
            for key, limiter in self._limiters.items()
            if now - getattr(limiter, "last_used", 0.0) > self._config.idle_ttl_seconds
        ]
        for key in idle_keys:
            del self._limiters[key]
            if len(self._limiters) <= target:
                break
        while len(self._limiters) > target:
            oldest_key = min(
                self._limiters,
                key=lambda k: getattr(self._limiters[k], "last_used", 0.0),
            )
            del self._limiters[oldest_key]

    def _get_limiter(self, key: str) -> TokenBucket | SlidingWindow:
        """Get or create a limiter for a key."""
        with self._lock:
            if key not in self._limiters:
                self._evict_idle(time.monotonic())
                if self._config.algorithm == "token_bucket":
                    refill_rate = self._config.requests_per_minute / 60.0
                    self._limiters[key] = TokenBucket(
                        capacity=self._config.burst_size,
                        refill_rate=refill_rate,
                    )
                else:
                    self._limiters[key] = SlidingWindow(
                        max_requests=self._config.requests_per_minute,
                        window_seconds=self._config.window_seconds,
                    )
            return self._limiters[key]

    def allow(self, key: str) -> bool:
        """
        Check if a request from the given key is allowed.

        Args:
            key: Rate limit key (user ID, IP, API key).

        Returns:
            True if allowed, False if rate limit exceeded.
        """
        limiter = self._get_limiter(key)
        if isinstance(limiter, TokenBucket):
            return limiter.consume()
        return limiter.allow()

    def reset(self, key: str | None = None) -> None:
        """
        Reset rate limit state.

        Args:
            key: Specific key to reset, or None to reset all.
        """
        with self._lock:
            if key is None:
                self._limiters.clear()
            elif key in self._limiters:
                del self._limiters[key]

    def get_status(self, key: str) -> dict[str, Any]:
        """
        Get rate limit status for a key.

        Args:
            key: Rate limit key.

        Returns:
            Dictionary with status information.
        """
        limiter = self._get_limiter(key)
        if isinstance(limiter, TokenBucket):
            return {
                "algorithm": "token_bucket",
                "available_tokens": limiter.available_tokens,
                "capacity": limiter._capacity,
            }
        return {
            "algorithm": "sliding_window",
            "current_count": limiter.current_count,
            "max_requests": limiter._max_requests,
            "window_seconds": limiter._window_seconds,
        }
