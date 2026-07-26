"""HTTP response helpers and FastAPI exception handlers.

Every API response uses a single JSON envelope:

    {"success": true,  "data": ...}
    {"success": false, "error": "message"}

Mirrors golang-commons/httputil/response.go.
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse, Response

from python_commons.apperror import AppError
from python_commons.logging import get_logger

log = get_logger("httputil")


def envelope(data: Any) -> dict[str, Any]:
    """Wrap a payload in the success envelope."""
    return {"success": True, "data": data}


def ok(data: Any) -> JSONResponse:
    """200 response with the success envelope."""
    return JSONResponse(envelope(data), status_code=200)


def created(data: Any) -> JSONResponse:
    """201 response with the success envelope."""
    return JSONResponse(envelope(data), status_code=201)


def no_content() -> Response:
    """204 response with no body."""
    return Response(status_code=204)


def error(status_code: int, message: str) -> JSONResponse:
    """Error response with the failure envelope."""
    return JSONResponse({"success": False, "error": message}, status_code=status_code)


def register_exception_handlers(app: FastAPI) -> None:
    """Register handlers that translate exceptions into the error envelope.

    - AppError        -> its own status code and client-safe message
    - validation      -> 400 bad input
    - anything else   -> 500 "internal server error" (details only logged)
    """

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            log.error("internal error", error=str(exc), cause=repr(exc.cause))
        return error(exc.status_code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return error(400, f"invalid request: {exc.errors()[0]['msg'] if exc.errors() else 'bad input'}")

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error", error=str(exc))
        return error(500, "internal server error")
