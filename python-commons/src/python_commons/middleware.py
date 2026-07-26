"""Pure-ASGI middleware for python-system services.

Mirrors golang-commons/httputil/middleware.go:
RequestID -> Recovery (exception handlers) -> MaxBodySize -> ContentType
-> Metrics -> Logging. CORS is provided by Starlette's CORSMiddleware and
must be registered first (outermost).
"""

import re
import time
import uuid

import structlog
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from python_commons import metrics as prom
from python_commons.logging import get_logger

REQUEST_ID_HEADER = "x-request-id"

# Normalize high-cardinality path segments (UUIDs) so Prometheus labels
# stay bounded: /rest/v1/items/<uuid> -> /rest/v1/items/{id}
_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def normalize_path(path: str) -> str:
    return _UUID_RE.sub("{id}", path)


def _status_from_scope(scope: Scope) -> int:
    return scope.get("status_code", 500)


class RequestIDMiddleware:
    """Propagate or generate X-Request-ID and bind it to the log context."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        request_id = headers.get(REQUEST_ID_HEADER) or uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).append((REQUEST_ID_HEADER.encode(), request_id.encode()))
            await send(message)

        await self.app(scope, receive, send_with_request_id)


class MaxBodySizeMiddleware:
    """Reject requests whose declared body exceeds the limit (DoS mitigation)."""

    def __init__(self, app: ASGIApp, max_bytes: int = 1 << 20) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        content_length = headers.get("content-length")
        if content_length and content_length.isdigit() and int(content_length) > self.max_bytes:
            await _json_error(send, 413, "request body too large")
            return
        await self.app(scope, receive, send)


class ContentTypeMiddleware:
    """Require application/json on mutating REST requests."""

    _MUTATING = {"POST", "PUT", "PATCH"}

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = scope.get("method", "")
        path = scope.get("path", "")
        if method in self._MUTATING and path.startswith("/rest/"):
            headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            content_type = headers.get("content-type", "")
            if not content_type.startswith("application/json"):
                await _json_error(send, 415, "content type must be application/json")
                return
        await self.app(scope, receive, send)


class MetricsMiddleware:
    """Record Prometheus metrics for every HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") == "/metrics":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = normalize_path(scope.get("path", ""))
        prom.ACTIVE_REQUESTS.inc()
        start = time.perf_counter()
        status = 500

        async def send_tracking_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_tracking_status)
        finally:
            duration = time.perf_counter() - start
            prom.ACTIVE_REQUESTS.dec()
            prom.REQUEST_DURATION_SECONDS.labels(method=method, path=path).observe(duration)
            prom.HTTP_REQUESTS_TOTAL.labels(method=method, path=path, status=str(status)).inc()
            if status >= 400:
                prom.ERRORS_TOTAL.labels(method=method, path=path, status=str(status)).inc()


class AuthMiddleware:
    """Optional JWT bearer auth for /rest/* routes.

    When enabled is False the middleware is a no-op. Admin, metrics, and
    OpenAPI paths stay open so probes and docs keep working.
    """

    _PUBLIC_PREFIXES = ("/admin/", "/metrics", "/docs", "/redoc", "/openapi.json")

    def __init__(self, app: ASGIApp, *, enabled: bool, jwt_secret: str) -> None:
        self.app = app
        self.enabled = enabled
        self.jwt_secret = jwt_secret

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if not path.startswith("/rest/") or any(path.startswith(p) for p in self._PUBLIC_PREFIXES):
            await self.app(scope, receive, send)
            return

        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        auth = headers.get("authorization", "")
        if not auth.lower().startswith("bearer "):
            await _json_error(send, 401, "missing bearer token")
            return
        token = auth[7:].strip()
        if not token:
            await _json_error(send, 401, "missing bearer token")
            return

        from python_commons import apperror
        from python_commons.auth import verify_token

        try:
            user = verify_token(self.jwt_secret, token)
        except apperror.AppError as exc:
            await _json_error(send, exc.status_code, exc.message)
            return

        structlog.contextvars.bind_contextvars(user_id=user.subject)
        scope.setdefault("state", {})
        if isinstance(scope["state"], dict):
            scope["state"]["user"] = user
        await self.app(scope, receive, send)


class LoggingMiddleware:
    """Structured access log for every HTTP request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.log = get_logger("http")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        client = scope.get("client")
        start = time.perf_counter()
        status = 500

        async def send_tracking_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_tracking_status)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            log_fn = self.log.warning if status >= 500 else self.log.info
            log_fn(
                "http request",
                method=method,
                path=path,
                status=status,
                duration_ms=duration_ms,
                client=client[0] if client else "",
            )


async def _json_error(send: Send, status: int, message: str) -> None:
    """Write a JSON error envelope directly at the ASGI level."""
    import json

    body = json.dumps({"success": False, "error": message}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": body})
