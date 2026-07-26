"""Application error type carried across layers.

Mirrors golang-commons/apperror: an error with an HTTP status code and a
client-safe message. Internal details are logged, never leaked to clients.
"""


class AppError(Exception):
    """Error with an HTTP status code and a client-safe message."""

    def __init__(self, status_code: int, message: str, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.cause = cause

    def __str__(self) -> str:
        if self.cause is not None:
            return f"{self.message}: {self.cause}"
        return self.message


def bad_input(message: str) -> AppError:
    return AppError(400, message)


def unauthorized(message: str = "unauthorized") -> AppError:
    return AppError(401, message)


def forbidden(message: str = "forbidden") -> AppError:
    return AppError(403, message)


def not_found(message: str, cause: Exception | None = None) -> AppError:
    return AppError(404, message, cause)


def conflict(message: str) -> AppError:
    return AppError(409, message)


def internal(op: str, cause: Exception | None = None) -> AppError:
    return AppError(500, f"internal error during {op}", cause)
