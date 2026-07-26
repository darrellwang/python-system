"""Unit tests for JWT helpers and AuthMiddleware."""

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from python_commons import apperror
from python_commons.auth import issue_token, verify_token
from python_commons.middleware import AuthMiddleware

JWT_SECRET = "test-secret-at-least-32-bytes-long!!"


def test_issue_and_verify_token() -> None:
    token = issue_token(JWT_SECRET, "user-1", role="admin")
    user = verify_token(JWT_SECRET, token)
    assert user.subject == "user-1"
    assert user.claims["role"] == "admin"


def test_verify_rejects_bad_token() -> None:
    with pytest.raises(apperror.AppError) as exc_info:
        verify_token(JWT_SECRET, "not-a-jwt")
    assert exc_info.value.status_code == 401


async def _ok(_request):
    return JSONResponse({"ok": True})


def _app(*, enabled: bool) -> Starlette:
    app = Starlette(routes=[Route("/rest/v1/items", _ok), Route("/admin/health/liveness", _ok)])
    return AuthMiddleware(app, enabled=enabled, jwt_secret=JWT_SECRET)


def test_auth_disabled_allows_rest() -> None:
    client = TestClient(_app(enabled=False))
    assert client.get("/rest/v1/items").status_code == 200


def test_auth_enabled_requires_bearer() -> None:
    client = TestClient(_app(enabled=True))
    assert client.get("/rest/v1/items").status_code == 401
    token = issue_token(JWT_SECRET, "u1")
    resp = client.get("/rest/v1/items", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


def test_auth_enabled_skips_admin() -> None:
    client = TestClient(_app(enabled=True))
    assert client.get("/admin/health/liveness").status_code == 200
