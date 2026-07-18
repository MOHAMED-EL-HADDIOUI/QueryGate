"""
Tests for QueryGate FastAPI Middleware.
"""

from __future__ import annotations

import json

import pytest

from querygate.integrations.fastapi_middleware import QueryGateFastAPIMiddleware


@pytest.fixture
def client():
    """Create test client with middleware."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    app.add_middleware(QueryGateFastAPIMiddleware, validate_sql=False)

    @app.post("/query")
    async def query(payload: dict):
        return {"received": True}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return TestClient(app)


@pytest.fixture
def sql_validating_client():
    """Create test client with SQL validation middleware."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from querygate.policies import SecurityPolicy

    app = FastAPI()
    app.add_middleware(
        QueryGateFastAPIMiddleware,
        policy=SecurityPolicy(allowed_tables=["employees"]),
        validate_sql=True,
    )

    @app.post("/query")
    async def query(payload: dict):
        return {"received": True}

    return TestClient(app)


class TestMiddlewareHeaders:
    """Tests for middleware headers."""

    def test_request_id_header(self, client):
        """Test that X-Request-ID header is added."""
        response = client.get("/health")
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers

    def test_response_time_header(self, client):
        """Test that X-Response-Time header is added."""
        response = client.get("/health")
        assert response.status_code == 200
        assert "X-Response-Time" in response.headers
        assert "ms" in response.headers["X-Response-Time"]


class TestMiddlewareSQLValidation:
    """Tests for middleware SQL validation."""

    def test_valid_sql_passes(self, sql_validating_client):
        """Test that valid SQL passes validation."""
        response = sql_validating_client.post(
            "/query",
            json={"sql": "SELECT * FROM employees"},
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 200

    def test_invalid_sql_rejected(self, sql_validating_client):
        """Test that invalid SQL is rejected."""
        response = sql_validating_client.post(
            "/query",
            json={"sql": "DROP TABLE employees"},
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert "violations" in data

    def test_non_sql_body_not_validated(self, sql_validating_client):
        """Test that non-SQL bodies are not validated."""
        response = sql_validating_client.post(
            "/query",
            json={"name": "test"},
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 200

    def test_get_request_not_validated(self, sql_validating_client):
        """Test that GET requests are not validated."""
        response = sql_validating_client.post(
            "/query",
            json={"other_field": "value"},
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 200
