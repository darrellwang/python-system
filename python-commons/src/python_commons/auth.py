"""JWT bearer authentication helpers.

When AUTH_ENABLED is false (default in local DEV), requests pass through.
When enabled, /rest/* requires Authorization: Bearer <jwt> signed with JWT_SECRET.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import jwt

from python_commons import apperror

ALGORITHM = "HS256"


@dataclass(frozen=True, slots=True)
class AuthUser:
    """Authenticated principal extracted from a JWT."""

    subject: str
    claims: dict[str, Any]


def issue_token(secret: str, subject: str, *, expires_seconds: int = 3600, **extra: Any) -> str:
    """Issue an HS256 JWT (used by tests and local tooling)."""
    from datetime import UTC, datetime, timedelta

    payload = {
        "sub": subject,
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(seconds=expires_seconds),
        **extra,
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def verify_token(secret: str, token: str) -> AuthUser:
    """Validate a bearer token and return the authenticated user."""
    try:
        claims = jwt.decode(token, secret, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise apperror.unauthorized("token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise apperror.unauthorized("invalid token") from exc
    subject = claims.get("sub")
    if not subject:
        raise apperror.unauthorized("token missing subject")
    return AuthUser(subject=str(subject), claims=claims)
