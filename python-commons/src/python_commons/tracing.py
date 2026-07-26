"""OpenTelemetry bootstrap for FastAPI services.

Traces HTTP (FastAPI + httpx). NATS propagation uses X-Request-ID / baggage
via structlog context; span attributes are attached around publish/subscribe.
"""

from __future__ import annotations

from typing import Any

import structlog

log = structlog.get_logger("tracing")

_initialized = False


def setup_tracing(service_name: str, *, enabled: bool = True, endpoint: str = "") -> None:
    """Initialize the global TracerProvider once per process.

    When enabled is false, this is a no-op so local DEV stays light.
    endpoint is an OTLP/HTTP collector URL (e.g. http://localhost:4318).
    """
    global _initialized
    if not enabled or _initialized:
        return

    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)

    if endpoint:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    # Without an endpoint, keep an in-process provider so instrumentation still
    # creates spans (useful for local/dev and tests) without noisy console export.

    trace.set_tracer_provider(provider)
    _initialized = True
    log.info("tracing initialized", service=service_name, endpoint=endpoint or "in-process")


def instrument_fastapi(app: Any) -> None:
    if not _initialized:
        return
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)


def instrument_httpx() -> None:
    if not _initialized:
        return
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

    HTTPXClientInstrumentor().instrument()


def tracer(name: str = "python-system"):
    from opentelemetry import trace

    return trace.get_tracer(name)
