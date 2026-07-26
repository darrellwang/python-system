"""NATS connection helpers (nats-py) with JetStream bootstrap.

Mirrors golang-commons/messaging: connect with retry so services can start
before the message broker is ready. Domain events use JetStream; request-reply
stays on Core NATS.
"""

from __future__ import annotations

import asyncio

import nats
from nats.aio.client import Client as NatsClient
from nats.js import JetStreamContext
from nats.js.api import RetentionPolicy, StorageType, StreamConfig
from nats.js.errors import NotFoundError

from python_commons.logging import get_logger

log = get_logger("nats")

EVENTS_STREAM = "EVENTS"
EVENTS_SUBJECTS = ["item.>", "order.>"]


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


async def ensure_events_stream(js: JetStreamContext) -> None:
    """Create or update the shared domain-events JetStream stream."""
    cfg = StreamConfig(
        name=EVENTS_STREAM,
        subjects=EVENTS_SUBJECTS,
        retention=RetentionPolicy.LIMITS,
        storage=StorageType.FILE,
        max_age=7 * 24 * 60 * 60,  # 7 days
    )
    try:
        await js.stream_info(EVENTS_STREAM)
        await js.update_stream(cfg)
        log.info("jetstream stream updated", stream=EVENTS_STREAM)
    except NotFoundError:
        await js.add_stream(cfg)
        log.info("jetstream stream created", stream=EVENTS_STREAM)


def jetstream(nc: NatsClient) -> JetStreamContext:
    return nc.jetstream()


async def health_check(nc: NatsClient) -> None:
    """Raise if the NATS connection is not usable (readiness probe)."""
    if nc.is_closed or not nc.is_connected:
        raise ConnectionError("nats not connected")
    # Round-trip to the server; raises when the broker is unreachable.
    await nc.flush(timeout=2)


async def subscribe_jetstream(
    js: JetStreamContext,
    subject: str,
    *,
    durable: str,
    cb,
    queue: str | None = None,
) -> None:
    """Subscribe with a durable push consumer and manual ack.

    When queue is set, multiple service replicas share the consumer as a
    queue group (exactly-once delivery across the group).
    """
    await js.subscribe(subject, cb=cb, durable=durable, manual_ack=True, queue=queue)
    log.info("jetstream subscribed", subject=subject, durable=durable, queue=queue)
