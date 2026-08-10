"""
Tests for QueryGate Audit Logging.
"""

import json
import os
import tempfile

from querygate.audit import AuditEvent, AuditLogger
from querygate.models import (
    SecurityViolation,
    SQLValidationResult,
    ValidationStatus,
    ViolationType,
)


class TestAuditEvent:
    """Test immutable audit event."""

    def test_create_event(self):
        """Should create audit event with required fields."""
        event = AuditEvent(
            timestamp="2024-01-01T00:00:00Z",
            request_id="req_123",
            user_id="user_456",
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
            tables=["employees"],
            functions=[],
            schemas=[],
        )
        assert event.request_id == "req_123"
        assert event.decision == "allowed"

    def test_to_dict(self):
        """Should convert to dictionary."""
        event = AuditEvent(
            timestamp="2024-01-01T00:00:00Z",
            request_id="req_123",
            user_id=None,
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
            tables=[],
            functions=[],
            schemas=[],
        )
        d = event.to_dict()
        assert isinstance(d, dict)
        assert d["request_id"] == "req_123"

    def test_to_json(self):
        """Should serialize to JSON."""
        event = AuditEvent(
            timestamp="2024-01-01T00:00:00Z",
            request_id="req_123",
            user_id=None,
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
            tables=[],
            functions=[],
            schemas=[],
        )
        json_str = event.to_json()
        parsed = json.loads(json_str)
        assert parsed["request_id"] == "req_123"


class TestAuditLogger:
    """Test audit logger."""

    def setup_method(self):
        self.logger = AuditLogger()

    def test_create_event(self):
        """Should create audit event."""
        event = self.logger.create_event(
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
        )
        assert isinstance(event, AuditEvent)
        assert event.decision == "allowed"

    def test_log_event(self):
        """Should log event."""
        event = self.logger.create_event(
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
        )
        self.logger.log(event)
        assert len(self.logger.events) == 1

    def test_log_multiple_events(self):
        """Should log multiple events."""
        for i in range(5):
            event = self.logger.create_event(
                sql=f"SELECT {i} FROM employees",
                normalized_sql=f"select {i} from employees",
                decision="allowed",
                policy="default",
                duration_ms=5.0,
            )
            self.logger.log(event)
        assert len(self.logger.events) == 5

    def test_get_events_with_filter(self):
        """Should filter events by decision."""
        for i in range(5):
            decision = "allowed" if i % 2 == 0 else "rejected"
            event = self.logger.create_event(
                sql=f"SELECT {i} FROM employees",
                normalized_sql=f"select {i} from employees",
                decision=decision,
                policy="default",
                duration_ms=5.0,
            )
            self.logger.log(event)

        allowed = self.logger.get_events(decision="allowed")
        assert len(allowed) == 3

        rejected = self.logger.get_events(decision="rejected")
        assert len(rejected) == 2

    def test_get_events_with_user_filter(self):
        """Should filter events by user_id."""
        for i in range(5):
            user_id = "user_1" if i < 3 else "user_2"
            event = self.logger.create_event(
                sql=f"SELECT {i} FROM employees",
                normalized_sql=f"select {i} from employees",
                decision="allowed",
                policy="default",
                duration_ms=5.0,
                user_id=user_id,
            )
            self.logger.log(event)

        user1_events = self.logger.get_events(user_id="user_1")
        assert len(user1_events) == 3

    def test_get_events_with_limit(self):
        """Should limit returned events."""
        for i in range(10):
            event = self.logger.create_event(
                sql=f"SELECT {i} FROM employees",
                normalized_sql=f"select {i} from employees",
                decision="allowed",
                policy="default",
                duration_ms=5.0,
            )
            self.logger.log(event)

        limited = self.logger.get_events(limit=3)
        assert len(limited) == 3

    def test_clear(self):
        """Should clear all events."""
        event = self.logger.create_event(
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
        )
        self.logger.log(event)
        self.logger.clear()
        assert len(self.logger.events) == 0

    def test_redact_sql(self):
        """Should redact SQL when enabled."""
        logger = AuditLogger(redact_sql=True)
        event = logger.create_event(
            sql="SELECT * FROM employees",
            normalized_sql="select * from employees",
            decision="allowed",
            policy="default",
            duration_ms=5.0,
        )
        assert event.sql == "[REDACTED]"

    def test_log_to_file(self):
        """Should log to file when configured."""
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".jsonl") as f:
            log_file = f.name

        try:
            logger = AuditLogger(log_file=log_file)
            event = logger.create_event(
                sql="SELECT * FROM employees",
                normalized_sql="select * from employees",
                decision="allowed",
                policy="default",
                duration_ms=5.0,
            )
            logger.log(event)

            with open(log_file) as f:
                lines = f.readlines()
            assert len(lines) == 1
            parsed = json.loads(lines[0])
            assert parsed["decision"] == "allowed"
        finally:
            os.unlink(log_file)

    def test_event_with_validation_result(self):
        """Should extract violation details from validation result."""
        result = SQLValidationResult(
            status=ValidationStatus.FAIL,
            sql="DROP TABLE employees",
            violations=[
                SecurityViolation(
                    violation_type=ViolationType.STATEMENT_DENIED,
                    message="Only SELECT queries are permitted.",
                )
            ],
        )
        event = self.logger.create_event(
            sql="DROP TABLE employees",
            normalized_sql="drop table employees",
            decision="rejected",
            policy="default",
            duration_ms=5.0,
            validation_result=result,
        )
        assert event.violation_type == "statement_denied"
        assert event.violation_message == "Only SELECT queries are permitted."

    def test_max_events_bounded(self):
        """The in-memory event store is bounded by max_events."""
        logger = AuditLogger(max_events=3)
        for _ in range(20):
            event = logger.create_event(
                sql="SELECT * FROM employees",
                normalized_sql="select * from employees",
                decision="allowed",
                policy="default",
                duration_ms=1.0,
            )
            logger.log(event)

        assert len(logger.events) == 3
