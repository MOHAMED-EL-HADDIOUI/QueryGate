"""
Tests for QueryGate FastAPI API.
"""

from __future__ import annotations

import pytest

from querygate.api.app import create_app


@pytest.fixture
def client():
    """Create test client."""
    from fastapi.testclient import TestClient

    app = create_app()
    return TestClient(app)


class TestHealthEndpoints:
    """Tests for health endpoints."""

    def test_health(self, client):
        """Test health endpoint."""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data

    def test_ready(self, client):
        """Test readiness endpoint."""
        response = client.get("/api/v1/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"

    def test_version(self, client):
        """Test version endpoint."""
        response = client.get("/api/v1/version")
        assert response.status_code == 200
        data = response.json()
        assert "version" in data
        assert "python_version" in data
        assert "sqlglot_version" in data
        assert "features" in data


class TestValidateEndpoint:
    """Tests for validate endpoint."""

    def test_validate_valid_sql(self, client):
        """Test validating valid SQL."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT * FROM employees"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is True
        assert data["statement_type"] in ("SELECT", "Select")

    def test_validate_invalid_sql(self, client):
        """Test validating invalid SQL."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "DROP TABLE employees"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is False
        assert len(data["violations"]) > 0

    def test_validate_empty_sql(self, client):
        """Test validating empty SQL."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": ""},
        )
        assert response.status_code == 422  # Validation error


class TestPolicyEndpoint:
    """Tests for policy endpoint."""

    def test_get_policy(self, client):
        """Test getting current policy."""
        response = client.get("/api/v1/policy")
        assert response.status_code == 200
        data = response.json()
        assert "allowed_tables" in data
        assert "blocked_tables" in data
        assert "blocked_functions" in data
        assert "allow_updates" in data

    def test_update_policy(self, client):
        """Test updating policy."""
        response = client.put(
            "/api/v1/policy",
            json={"allowed_tables": ["users", "orders"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["allowed_tables"] == ["users", "orders"]


class TestMetricsEndpoint:
    """Tests for metrics endpoint."""

    def test_metrics(self, client):
        """Test metrics endpoint."""
        response = client.get("/api/v1/metrics")
        assert response.status_code == 200
        data = response.json()
        assert "metrics" in data


class TestErrorHandling:
    """Tests for error handling."""

    def test_404(self, client):
        """Test 404 error."""
        response = client.get("/api/v1/nonexistent")
        assert response.status_code == 404
