"""API-level tests for auth middleware wiring (no DB/NATS lifespan)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from python_commons import httputil
from python_commons.auth import issue_token
from python_commons.middleware import AuthMiddleware, RequestIDMiddleware

JWT_SECRET = "test-secret-at-least-32-bytes-long!!"


def _minimal_app(*, auth_enabled: bool) -> FastAPI:
    app = FastAPI()
    app.add_middleware(AuthMiddleware, enabled=auth_enabled, jwt_secret=JWT_SECRET)
    app.add_middleware(RequestIDMiddleware)
    httputil.register_exception_handlers(app)

    @app.get("/rest/v1/items")
    async def list_items() -> dict:
        return httputil.envelope({"items": []})

    @app.get("/admin/health/liveness")
    async def liveness() -> dict:
        return httputil.envelope({"status": "ok"})

    return app


def test_rest_open_when_auth_disabled() -> None:
    client = TestClient(_minimal_app(auth_enabled=False))
    assert client.get("/rest/v1/items").status_code == 200


def test_rest_requires_jwt_when_auth_enabled() -> None:
    client = TestClient(_minimal_app(auth_enabled=True))
    assert client.get("/rest/v1/items").status_code == 401
    token = issue_token(JWT_SECRET, "tester")
    resp = client.get("/rest/v1/items", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["success"] is True


def test_admin_always_open() -> None:
    client = TestClient(_minimal_app(auth_enabled=True))
    assert client.get("/admin/health/liveness").status_code == 200
