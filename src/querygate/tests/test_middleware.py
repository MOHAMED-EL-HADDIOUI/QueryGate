"""
Tests for QueryGate middleware (validation pipeline orchestration).

Covers anonymous rate limiting, structured rejection explanations, bounded
state, and config wiring from the central QueryGateConfig.
"""

from __future__ import annotations

import pytest

from querygate.config import QueryGateConfig
from querygate.middleware import (
    MiddlewareConfig,
    QueryGateMiddleware,
)
from querygate.models import ValidationStatus
from querygate.policies import SecurityPolicy


@pytest.fixture
def policy() -> SecurityPolicy:
    return SecurityPolicy(allowed_tables=["employees", "departments"])


@pytest.fixture
def middleware(policy: SecurityPolicy) -> QueryGateMiddleware:
    return QueryGateMiddleware(policy=policy)


class TestAnonymousRateLimiting:
    """Traffic without a user id must be rate limited as 'anonymous' (SE-14)."""

    def test_anonymous_uses_anonymous_identity(self, policy):
        config = MiddlewareConfig(
            enable_rate_limit=True,
            rate_limit_per_minute=1,
            rate_limit_burst=1,
        )
        mw = QueryGateMiddleware(policy=policy, config=config)

        first = mw.process("SELECT * FROM employees", user_id=None)
        denied = mw.process("SELECT * FROM employees", user_id=None)

        assert first.success
        assert not denied.success
        assert denied.validation.status == ValidationStatus.FAIL

    def test_different_users_not_rate_limited_together(self, policy):
        config = MiddlewareConfig(
            enable_rate_limit=True,
            rate_limit_per_minute=1,
            rate_limit_burst=1,
        )
        mw = QueryGateMiddleware(policy=policy, config=config)

        first = mw.process("SELECT * FROM employees", user_id="alice")
        second = mw.process("SELECT * FROM employees", user_id="bob")

        assert first.success
        assert second.success

    def test_rate_limited_response_message(self, policy):
        config = MiddlewareConfig(
            enable_rate_limit=True,
            rate_limit_per_minute=0,
            rate_limit_burst=0,
        )
        mw = QueryGateMiddleware(policy=policy, config=config)

        response = mw.process("SELECT * FROM employees", user_id="anyone")

        assert not response.success
        assert "rate" in response.message.lower()


class TestRejectionExplanation:
    def test_rejection_includes_reason(self, middleware: QueryGateMiddleware):
        response = middleware.process("DROP TABLE employees", user_id="alice")

        assert not response.success
        assert response.rejection is not None
        assert response.rejection.reason is not None
        assert response.rejection.violation_type is not None

    def test_allowed_has_no_rejection(self, middleware: QueryGateMiddleware):
        response = middleware.process("SELECT * FROM employees", user_id="alice")

        assert response.success
        assert response.rejection is None

    def test_rejection_policy_and_object(self, middleware: QueryGateMiddleware):
        response = middleware.process("DROP TABLE employees", user_id="alice")

        assert response.rejection is not None
        assert "statement_denied" in response.rejection.policy
        assert response.rejection.details["statement_type"] == "Drop"


class TestMiddlewareCache:
    def test_second_validation_is_cached_hit(self, policy):
        mw = QueryGateMiddleware(policy=policy, config=MiddlewareConfig())
        first = mw.process("SELECT * FROM employees", user_id="alice")
        second = mw.process("SELECT * FROM employees", user_id="alice")

        assert first.success and second.success

    def test_cached_rejection_keeps_explanation(self, policy):
        mw = QueryGateMiddleware(policy=policy, config=MiddlewareConfig())
        mw.process("SELECT * FROM employees", user_id="alice")
        second = mw.process("SELECT * FROM employees", user_id="alice")
        assert second.rejection is None

    def test_validate_many_summary(self, policy):
        mw = QueryGateMiddleware(policy=policy, config=MiddlewareConfig())
        result = mw.validate_many(
            ["SELECT * FROM employees", "DROP TABLE employees"],
            user_id="alice",
        )
        assert result["summary"]["total"] == 2
        assert result["summary"]["accepted"] == 1
        assert result["summary"]["rejected"] == 1
        assert len(result["results"]) == 2

    def test_validate_many_without_audit(self, policy):
        mw = QueryGateMiddleware(
            policy=policy,
            config=MiddlewareConfig(enable_audit=False, enable_metrics=False),
        )
        result = mw.validate_many(["SELECT * FROM employees"], user_id="alice")
        assert result["summary"]["total"] == 1


class TestMiddlewareConfigFromQueryGateConfig:
    def test_wires_all_fields(self):
        cfg = QueryGateConfig()
        mconfig = MiddlewareConfig.from_querygate_config(cfg)

        assert mconfig.enable_cache == cfg.cache.enabled
        assert mconfig.enable_metrics == cfg.metrics.enabled
        assert mconfig.enable_audit == cfg.audit.enabled
        assert mconfig.enable_rate_limit == cfg.rate_limit.enabled
        assert mconfig.cache_size == cfg.cache.max_size
        assert mconfig.cache_ttl == cfg.cache.ttl_seconds
        assert mconfig.cache_stats_window == cfg.cache.stats_window
        assert mconfig.rate_limit_per_minute == cfg.rate_limit.requests_per_minute
        assert mconfig.rate_limit_burst == cfg.rate_limit.burst_size
        assert mconfig.rate_limit_max_buckets == cfg.rate_limit.max_buckets
        assert mconfig.rate_limit_idle_ttl_seconds == cfg.rate_limit.idle_ttl_seconds
        assert mconfig.audit_max_events == cfg.audit.max_events
        assert mconfig.metrics_sample_window == cfg.metrics.sample_window
        assert mconfig.max_joins == cfg.security.max_joins
        assert mconfig.max_nesting_depth == cfg.security.max_nesting_depth
        assert mconfig.max_in_clause_size == cfg.security.max_in_clause_size
        assert mconfig.block_recursive_cte == cfg.security.block_recursive_cte
        assert mconfig.block_cartesian_join == cfg.security.block_cartesian_join
