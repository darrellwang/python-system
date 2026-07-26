"""Prometheus metrics for HTTP services.

Metric names match golang-commons/httputil/metrics.go so dashboards and
alerts can be shared across languages. Process/runtime collectors
(memory, GC, FDs) are registered automatically by prometheus_client.
"""

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.requests import Request
from starlette.responses import Response

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "path", "status"],
)

REQUEST_DURATION_SECONDS = Histogram(
    "request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

ACTIVE_REQUESTS = Gauge(
    "active_requests",
    "Number of in-flight HTTP requests",
)

ERRORS_TOTAL = Counter(
    "errors_total",
    "Total number of HTTP error responses (status >= 400)",
    ["method", "path", "status"],
)


async def metrics_endpoint(_request: Request) -> Response:
    """Serve the Prometheus exposition format at /metrics."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
