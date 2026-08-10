"""
Tests for QueryGate FastAPI API.
"""

from __future__ import annotations

import pytest

from querygate.api.app import create_app
from querygate.api.dependencies import reset_globals

API_KEY = "test-api-key"
ADMIN_KEY = "test-admin-key"


@pytest.fixture(autouse=True)
def _clean_globals():
    """Reset dependency globals between tests."""
    from querygate.metrics import get_metrics

    reset_globals()
    get_metrics().reset()
    yield
    reset_globals()


@pytest.fixture
def client():
    """Create test client with authentication enabled."""
    from fastapi.testclient import TestClient

    app = create_app(api_key=API_KEY, admin_api_key=ADMIN_KEY)
    return TestClient(app)


def _headers(key: str | None = API_KEY) -> dict[str, str]:
    return {"X-API-Key": key} if key is not None else {}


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


class TestAuthentication:
    """Tests for API key authentication."""

    def test_validate_requires_key(self, client):
        """Test that validation requires an API key when configured."""
        response = client.post("/api/v1/validate", json={"sql": "SELECT 1"})
        assert response.status_code == 401
        assert response.json()["error"] == "unauthorized"

    def test_validate_rejects_wrong_key(self, client):
        """Test that an invalid key is rejected."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT 1"},
            headers=_headers("wrong-key"),
        )
        assert response.status_code == 401
        assert response.json()["error"] == "invalid_api_key"

    def test_validate_accepts_valid_key(self, client):
        """Test that a valid key is accepted."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT 1"},
            headers=_headers(),
        )
        assert response.status_code == 200
        assert response.json()["valid"] is True

    def test_validate_many_requires_key(self, client):
        """Test that batch validation requires a key."""
        response = client.post(
            "/api/v1/validate-many",
            json={"queries": ["SELECT 1"]},
        )
        assert response.status_code == 401

    def test_policy_get_requires_key(self, client):
        """Test that policy reads require a key."""
        response = client.get("/api/v1/policy")
        assert response.status_code == 401

    def test_policy_put_rejects_regular_key(self, client):
        """Test that policy mutation rejects non-admin keys."""
        response = client.put(
            "/api/v1/policy",
            json={"allowed_tables": ["x"]},
            headers=_headers(),
        )
        assert response.status_code == 403

    def test_policy_put_rejects_missing_key(self, client):
        """Test that policy mutation rejects missing keys."""
        response = client.put("/api/v1/policy", json={"allowed_tables": ["x"]})
        assert response.status_code == 401

    def test_policy_put_accepts_admin_key(self, client):
        """Test that policy mutation accepts the admin key."""
        response = client.put(
            "/api/v1/policy",
            json={"allowed_tables": ["users"]},
            headers=_headers(ADMIN_KEY),
        )
        assert response.status_code == 200
        assert response.json()["allowed_tables"] == ["users"]

    def test_auth_disabled_when_no_key_configured(self):
        """Test that authentication is disabled when no key is configured."""
        from fastapi.testclient import TestClient

        app = create_app()
        client = TestClient(app)
        response = client.post("/api/v1/validate", json={"sql": "SELECT 1"})
        assert response.status_code == 200


class TestValidateEndpoint:
    """Tests for validate endpoint."""

    def test_validate_valid_sql(self, client):
        """Test validating valid SQL."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT * FROM employees"},
            headers=_headers(),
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
            headers=_headers(),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is False
        assert len(data["violations"]) > 0
        assert data["rejection"] is not None
        assert data["rejection"]["reason"]

    def test_validate_explain_dml_rejected(self, client):
        """Test that EXPLAIN wrapping DML is rejected."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "EXPLAIN ANALYZE DELETE FROM employees"},
            headers=_headers(),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is False

    def test_validate_empty_sql(self, client):
        """Test validating empty SQL."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": ""},
            headers=_headers(),
        )
        assert response.status_code == 422  # Validation error


class TestExecuteEndpoint:
    """Tests for execute endpoint."""

    def test_execute_validation_failure(self, client):
        """Test that invalid SQL is rejected with 400."""
        response = client.post(
            "/api/v1/execute",
            json={"sql": "DROP TABLE employees"},
            headers=_headers(),
        )
        assert response.status_code == 400
        assert response.json()["error"] == "validation_failed"

    def test_execute_maps_timeout_to_504(self, client, monkeypatch):
        """Test that a timeout maps to 504."""
        from querygate.models import ExecutionResult
        from querygate.readonly import ReadOnlyExecutor

        class FailingExecutor(ReadOnlyExecutor):
            def execute(self, sql, timeout_seconds=None):
                return ExecutionResult(
                    success=False,
                    error="Query timed out or was canceled by the database.",
                    error_code="timeout",
                )

        monkeypatch.setattr("querygate.api.routes.get_executor", lambda: FailingExecutor())
        response = client.post(
            "/api/v1/execute",
            json={"sql": "SELECT * FROM employees"},
            headers=_headers(),
        )
        assert response.status_code == 504
        assert response.json()["error"] == "timeout"

    def test_execute_maps_connection_error_to_502(self, client, monkeypatch):
        """Test that a connection error maps to 502."""
        from querygate.models import ExecutionResult
        from querygate.readonly import ReadOnlyExecutor

        class FailingExecutor(ReadOnlyExecutor):
            def execute(self, sql, timeout_seconds=None):
                return ExecutionResult(
                    success=False,
                    error="Failed to connect to database",
                    error_code="connection_error",
                )

        monkeypatch.setattr("querygate.api.routes.get_executor", lambda: FailingExecutor())
        response = client.post(
            "/api/v1/execute",
            json={"sql": "SELECT * FROM employees"},
            headers=_headers(),
        )
        assert response.status_code == 502

    def test_execute_success_includes_truncation(self, client, monkeypatch):
        """Test that a successful execution reports truncation metadata."""
        from querygate.models import ExecutionResult
        from querygate.readonly import ReadOnlyExecutor

        class MockExecutor(ReadOnlyExecutor):
            def execute(self, sql, timeout_seconds=None):
                return ExecutionResult(
                    success=True,
                    columns=["a"],
                    rows=[{"a": 1}],
                    row_count=1,
                    execution_time_ms=1.0,
                    truncated=True,
                    max_rows=1000,
                )

        monkeypatch.setattr("querygate.api.routes.get_executor", lambda: MockExecutor())
        response = client.post(
            "/api/v1/execute",
            json={"sql": "SELECT * FROM employees"},
            headers=_headers(),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["truncated"] is True
        assert data["max_rows"] == 1000


class TestPolicyEndpoint:
    """Tests for policy endpoint."""

    def test_get_policy(self, client):
        """Test getting current policy."""
        response = client.get("/api/v1/policy", headers=_headers())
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
            headers=_headers(ADMIN_KEY),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["allowed_tables"] == ["users", "orders"]

    def test_policy_update_is_effective(self, client):
        """Test that an updated policy is enforced by validation."""
        client.put(
            "/api/v1/policy",
            json={"allowed_tables": ["users"]},
            headers=_headers(ADMIN_KEY),
        )
        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT * FROM employees"},
            headers=_headers(),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is False
        assert any(v["violation_type"] == "table_denied" for v in data["violations"])

        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT * FROM users"},
            headers=_headers(),
        )
        assert response.json()["valid"] is True


class TestMetricsEndpoint:
    """Tests for metrics endpoint."""

    def test_metrics_text_format(self, client):
        """Test metrics endpoint returns Prometheus text format."""
        response = client.get("/api/v1/metrics")
        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        assert "# TYPE querygate_requests_total counter" in response.text

    def test_metrics_reflect_requests(self, client):
        """Test that requests are reflected in the metrics."""
        client.post(
            "/api/v1/validate",
            json={"sql": "SELECT 1"},
            headers=_headers(),
        )
        response = client.get("/api/v1/metrics")
        assert "querygate_requests_total 1.0" in response.text


class TestErrorHandling:
    """Tests for error handling."""

    def test_404(self, client):
        """Test 404 error."""
        response = client.get("/api/v1/nonexistent")
        assert response.status_code == 404

    def test_error_response_includes_request_id(self, client):
        """Test that error responses include the request ID."""
        response = client.post("/api/v1/validate", json={"sql": "SELECT 1"})
        assert response.status_code == 401
        assert response.json()["request_id"] is not None

    def test_success_response_has_request_id_header(self, client):
        """Test that responses carry the X-Request-ID header."""
        response = client.post(
            "/api/v1/validate",
            json={"sql": "SELECT 1"},
            headers=_headers(),
        )
        assert response.headers.get("X-Request-ID")
