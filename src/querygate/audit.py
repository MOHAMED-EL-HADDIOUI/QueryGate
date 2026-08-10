"""
QueryGate Structured Audit Logging.

Provides immutable, append-only audit events with JSON serialization.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from .models import SQLValidationResult

logger = logging.getLogger("querygate.audit")


@dataclass(frozen=True)
class AuditEvent:
    """
    Immutable audit event for a query validation.

    Records all relevant information about a validation request
    for security auditing and compliance.
    """

    timestamp: str
    request_id: str
    user_id: str | None
    sql: str
    normalized_sql: str
    decision: str
    policy: str
    duration_ms: float
    tables: list[str]
    functions: list[str]
    schemas: list[str]
    statement_type: str | None = None
    violation_type: str | None = None
    violation_message: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)

    def to_json(self) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict(), default=str, ensure_ascii=False)


class AuditLogger:
    """
    Structured audit logger for QueryGate.

    Features:
    - JSON-serialized events
    - Deterministic schema
    - Optional SQL redaction
    - Append-only event stream

    Example:
        audit = AuditLogger(redact_sql=True)
        event = audit.create_event(
            sql="SELECT * FROM users",
            decision="allowed",
            duration_ms=5.0,
        )
        audit.log(event)
    """

    def __init__(
        self,
        redact_sql: bool = False,
        log_file: str | None = None,
        max_events: int = 10000,
    ) -> None:
        self._redact_sql = redact_sql
        self._log_file = log_file
        self._max_events = max(1, max_events)
        self._events: list[AuditEvent] = []

    def create_event(
        self,
        sql: str,
        normalized_sql: str,
        decision: str,
        policy: str,
        duration_ms: float,
        tables: list[str] | None = None,
        functions: list[str] | None = None,
        schemas: list[str] | None = None,
        user_id: str | None = None,
        request_id: str | None = None,
        statement_type: str | None = None,
        validation_result: SQLValidationResult | None = None,
        error: str | None = None,
    ) -> AuditEvent:
        """
        Create an immutable audit event.

        Args:
            sql: Original SQL statement.
            normalized_sql: Normalized SQL for caching.
            decision: "allowed" or "rejected".
            policy: Policy name or description.
            duration_ms: Processing time in milliseconds.
            tables: Tables referenced in the query.
            functions: Functions called in the query.
            schemas: Schemas accessed in the query.
            user_id: User identifier.
            request_id: Unique request identifier.
            statement_type: SQL statement type.
            validation_result: Full validation result.
            error: Error message if failed.

        Returns:
            Immutable AuditEvent.
        """
        if self._redact_sql:
            display_sql = "[REDACTED]"
            display_normalized = "[REDACTED]"
        else:
            display_sql = sql[:500]
            display_normalized = normalized_sql[:500]

        violation_type = None
        violation_message = None
        if validation_result and validation_result.violations:
            first_violation = validation_result.violations[0]
            violation_type = first_violation.violation_type.value
            violation_message = first_violation.message

        return AuditEvent(
            timestamp=datetime.now(UTC).isoformat(),
            request_id=request_id or str(uuid.uuid4()),
            user_id=user_id,
            sql=display_sql,
            normalized_sql=display_normalized,
            decision=decision,
            policy=policy,
            duration_ms=round(duration_ms, 3),
            tables=tables or [],
            functions=functions or [],
            schemas=schemas or [],
            statement_type=statement_type,
            violation_type=violation_type,
            violation_message=violation_message,
            error=error,
        )

    def log(self, event: AuditEvent) -> None:
        """
        Log an audit event.

        The in-memory event store is bounded by ``max_events``; once the bound
        is reached the oldest events are dropped.

        Args:
            event: The audit event to log.
        """
        self._events.append(event)
        if len(self._events) > self._max_events:
            del self._events[: len(self._events) - self._max_events]
        logger.info("Audit: %s", event.to_json())

        if self._log_file:
            self._write_to_file(event)

    def _write_to_file(self, event: AuditEvent) -> None:
        """Write event to audit log file."""
        log_file = self._log_file
        if log_file is None:
            return
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(event.to_json() + "\n")
        except Exception as e:
            logger.error("Failed to write audit event to file: %s", str(e))

    @property
    def events(self) -> list[AuditEvent]:
        """Get all logged events."""
        return list(self._events)

    def get_events(
        self,
        user_id: str | None = None,
        decision: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """
        Query audit events with optional filters.

        Args:
            user_id: Filter by user ID.
            decision: Filter by decision (allowed/rejected).
            limit: Maximum number of events to return.

        Returns:
            List of matching audit events.
        """
        filtered = self._events

        if user_id is not None:
            filtered = [e for e in filtered if e.user_id == user_id]

        if decision is not None:
            filtered = [e for e in filtered if e.decision == decision]

        return filtered[-limit:]

    def clear(self) -> None:
        """Clear all stored events."""
        self._events.clear()
