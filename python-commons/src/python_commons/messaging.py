"""NATS connection helpers (nats-py).

Mirrors golang-commons/messaging: connect with retry so services can start
before the message broker is ready.
"""

import asyncio

import nats
from nats.aio.client import Client as NatsClient

from python_commons.logging import get_logger

log = get_logger("nats")


async def connect(url: str, retries: int = 10, delay: float = 1.0) -> NatsClient:
    """Connect to NATS, retrying with a fixed delay.

    Raises the last connection error after all retries are exhausted.
    """
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            nc = await nats.connect(url, connect_timeout=5)
            log.info("nats connected", url=url, attempt=attempt)
            return nc
        except Exception as exc:  # nats raises various subclasses of Exception
            last_error = exc
            log.warning("nats connect failed, retrying", attempt=attempt, retries=retries, error=str(exc))
            await asyncio.sleep(delay)
    raise ConnectionError(f"could not connect to NATS at {url}: {last_error}")
