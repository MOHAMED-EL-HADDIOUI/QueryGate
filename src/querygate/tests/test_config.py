"""
Tests for QueryGate configuration layer.

Covers env-var parsing, constructor overrides, validation failures, and
bridges to the executor/policy layers.
"""

from __future__ import annotations

import pytest

from querygate.config import (
    CacheConfig,
    QueryGateConfig,
    RateLimitConfig,
    load_config,
)
from querygate.readonly import DatabaseConfig as ExecutorDatabaseConfig


class TestQueryGateConfigDefaults:
    def test_defaults_are_sane(self):
        cfg = QueryGateConfig()
        assert cfg.cache.max_size == 1024
        assert cfg.rate_limit.requests_per_minute == 100
        assert cfg.database.user == "querygate_reader"
        assert cfg.database.query_timeout_seconds == 30.0
        assert cfg.cors_origins == []

    def test_build_policy(self):
        cfg = QueryGateConfig(
            allowed_tables=["employees"],
            blocked_tables=["pg_authid"],
            allowed_schemas=["public"],
            blocked_schemas=["pg_catalog"],
        )
        policy = cfg.build_policy()
        assert "employees" in policy.allowed_tables
        assert "pg_authid" in policy.blocked_tables

    def test_to_executor_config(self):
        cfg = QueryGateConfig()
        cfg.database.query_timeout_seconds = 12.5
        cfg.database.max_rows = 500
        exec_cfg = cfg.database.to_executor_config()
        assert isinstance(exec_cfg, ExecutorDatabaseConfig)
        assert exec_cfg.query_timeout_seconds == 12.5
        assert exec_cfg.max_rows == 500
        assert exec_cfg.host == cfg.database.host


class TestLoadConfigOverrides:
    def test_overrides_apply(self):
        cfg = load_config(
            allowed_tables=["employees", "departments"],
            cors_origins=["https://app.example.com"],
        )
        assert cfg.allowed_tables == ["employees", "departments"]
        assert cfg.cors_origins == ["https://app.example.com"]

    def test_unknown_overrides_ignored(self):
        cfg = load_config(nonexistent_key=42)
        assert hasattr(cfg, "nonexistent_key") is False


class TestConfigValidation:
    def test_valid_config_passes(self):
        load_config()

    @pytest.mark.parametrize(
        "mutate",
        [
            lambda c: setattr(c.rate_limit, "requests_per_minute", 0),
            lambda c: setattr(c.rate_limit, "burst_size", -1),
            lambda c: setattr(c.rate_limit, "max_buckets", 0),
            lambda c: setattr(c.rate_limit, "idle_ttl_seconds", 0),
            lambda c: setattr(c.cache, "max_size", 0),
            lambda c: setattr(c.cache, "ttl_seconds", -5),
            lambda c: setattr(c.audit, "max_events", 0),
            lambda c: setattr(c.metrics, "sample_window", 0),
            lambda c: setattr(c.database, "query_timeout_seconds", 0),
            lambda c: setattr(c.database, "query_timeout_seconds", 90000),
            lambda c: setattr(c.database, "max_rows", 0),
            lambda c: setattr(c.database, "port", 0),
            lambda c: setattr(c.database, "port", 70000),
        ],
    )
    def test_invalid_values_raise(self, mutate):
        cfg = QueryGateConfig()
        mutate(cfg)
        with pytest.raises(ValueError):
            cfg.validate()

    def test_wildcard_cors_rejected(self):
        cfg = QueryGateConfig(cors_origins=["*"])
        with pytest.raises(ValueError, match="Wildcard"):
            cfg.validate()

    def test_relative_cors_origin_rejected(self):
        cfg = QueryGateConfig(cors_origins=["app.example.com"])
        with pytest.raises(ValueError, match="absolute URLs"):
            cfg.validate()


class TestEnvVarParsing:
    def test_list_env_vars_are_comma_separated(self, monkeypatch):
        monkeypatch.setenv("QUERYGATE_ALLOWED_TABLES", "employees, departments,  sales")
        cfg = QueryGateConfig()
        assert cfg.allowed_tables == ["employees", "departments", "sales"]

    def test_bool_env_var(self, monkeypatch):
        monkeypatch.setenv("QUERYGATE_ENABLE_CACHE", "false")
        assert CacheConfig().enabled is False

    def test_int_env_var(self, monkeypatch):
        monkeypatch.setenv("QUERYGATE_CACHE_SIZE", "2048")
        assert CacheConfig().max_size == 2048

    def test_api_key_reads_from_env(self, monkeypatch):
        monkeypatch.setenv("QUERYGATE_API_KEY", "secret-key")
        cfg = QueryGateConfig()
        assert cfg.auth.api_key == "secret-key"

    def test_env_can_be_overridden_by_constructor(self, monkeypatch):
        monkeypatch.setenv("QUERYGATE_CACHE_SIZE", "64")
        cfg = load_config(cache=CacheConfig(max_size=1024))
        assert cfg.cache.max_size == 1024

    def test_empty_env_list_returns_default(self, monkeypatch):
        monkeypatch.setenv("QUERYGATE_ALLOWED_TABLES", "")
        cfg = QueryGateConfig()
        assert cfg.allowed_tables == []


class TestRateLimitConfigIndependent:
    def test_direct_construction(self):
        config = RateLimitConfig(requests_per_minute=10, burst_size=2)
        assert config.requests_per_minute == 10
        assert config.burst_size == 2
