"""Structured logging setup (structlog).

Mirrors golang-commons/logger: DEV mode renders colored console output,
PROD mode renders one JSON object per line on stdout (collected by Fluent
Bit in Kubernetes).
"""

import logging
import sys

import structlog


def setup_logging(level: str = "info", mode: str = "DEV") -> None:
    """Configure structlog + stdlib logging.

    Args:
        level: debug / info / warning / error.
        mode: "DEV" for colored console output, "PROD" for JSON output.
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    shared_processors: list = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if mode.upper() == "PROD":
        renderer: structlog.types.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        logger_factory=structlog.PrintLoggerFactory(sys.stdout),
        cache_logger_on_first_use=True,
    )

    # Tame stdlib loggers (uvicorn, asyncpg, nats) to the same level.
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=log_level)


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a structlog logger, optionally bound with a component name."""
    logger = structlog.get_logger()
    if name:
        return logger.bind(component=name)
    return logger
