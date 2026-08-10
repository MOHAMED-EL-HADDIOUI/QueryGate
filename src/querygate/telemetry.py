"""
QueryGate OpenTelemetry Support.

Optional instrumentation for distributed tracing and observability.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

try:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

    OTEL_AVAILABLE = True
except ImportError:
    OTEL_AVAILABLE = False


@dataclass
class TelemetryConfig:
    """Configuration for OpenTelemetry."""

    enabled: bool = False
    service_name: str = "querygate"
    otlp_endpoint: str = "http://localhost:4317"
    console_export: bool = False


class TelemetryProvider:
    """
    OpenTelemetry instrumentation provider.

    Provides optional tracing for QueryGate operations.
    Gracefully degrades when OpenTelemetry is not installed.

    Example:
        telemetry = TelemetryProvider(enabled=True)
        with telemetry.span("QueryGate Validate") as span:
            span.set_attribute("sql.length", len(sql))
            result = validate(sql)
    """

    def __init__(self, config: TelemetryConfig | None = None) -> None:
        self._config = config or TelemetryConfig()
        self._tracer: Any = None

        if self._config.enabled and OTEL_AVAILABLE:
            self._init_tracer()

    def _init_tracer(self) -> None:
        """Initialize the OpenTelemetry tracer."""
        resource = Resource.create({"service.name": self._config.service_name})
        provider = TracerProvider(resource=resource)

        if self._config.console_export:
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

        trace.set_tracer_provider(provider)
        self._tracer = trace.get_tracer(self._config.service_name)

    @contextmanager
    def span(
        self,
        name: str,
        attributes: dict[str, Any] | None = None,
    ) -> Generator[Any, None, None]:
        """
        Create a tracing span.

        Args:
            name: Span name.
            attributes: Optional span attributes.

        Yields:
            Span object (or no-op if telemetry disabled).
        """
        if not self._config.enabled or self._tracer is None:
            yield _NoOpSpan()
            return

        with self._tracer.start_as_current_span(name) as span:
            if attributes:
                for key, value in attributes.items():
                    span.set_attribute(key, str(value))
            yield span

    def record_exception(self, exception: Exception, attributes: dict[str, Any] | None = None) -> None:
        """
        Record an exception in the current span.

        Args:
            exception: The exception to record.
            attributes: Optional attributes.
        """
        if not self._config.enabled or self._tracer is None:
            return

        current_span = trace.get_current_span()
        if current_span:
            current_span.record_exception(exception, attributes=attributes)

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        """
        Add an event to the current span.

        Args:
            name: Event name.
            attributes: Optional event attributes.
        """
        if not self._config.enabled or self._tracer is None:
            return

        current_span = trace.get_current_span()
        if current_span:
            current_span.add_event(name, attributes=attributes)


class _NoOpSpan:
    """No-op span for when telemetry is disabled."""

    def set_attribute(self, key: str, value: Any) -> None:
        pass

    def add_event(self, name: str, attributes: dict[str, Any] | None = None) -> None:
        pass

    def record_exception(self, exception: Exception, attributes: dict[str, Any] | None = None) -> None:
        pass

    def __enter__(self) -> _NoOpSpan:
        return self

    def __exit__(self, *args: Any) -> None:
        pass


def is_telemetry_available() -> bool:
    """Check if OpenTelemetry is available."""
    return OTEL_AVAILABLE
