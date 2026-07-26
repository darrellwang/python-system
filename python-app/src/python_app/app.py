"""Composition root: wires dependencies and builds the FastAPI app.

Mirrors golang-app/internal/app/app.go.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from nats.aio.client import Client as NatsClient

from python_app.adapters.messaging import NatsItemPublisher
from python_app.adapters.repository import ItemPostgresRepository
from python_app.config import AppConfig
from python_app.ports.http import ItemHandler
from python_app.service import ItemService
from python_commons import apperror, database, httputil, messaging
from python_commons.metrics import metrics_endpoint
from python_commons.middleware import (
    ContentTypeMiddleware,
    LoggingMiddleware,
    MaxBodySizeMiddleware,
    MetricsMiddleware,
    RequestIDMiddleware,
)
from python_events import (
    Event,
    GetItemRequest,
    ItemCreatedData,
    OrderCreatedData,
    Subjects,
)

log = structlog.get_logger("python-app")


def create_app(cfg: AppConfig) -> FastAPI:
    """Build the FastAPI application with all wiring."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # DB
        dsn = database.build_dsn(cfg.db_host, cfg.db_port, cfg.db_user, cfg.db_password, cfg.db_name, cfg.db_sslmode)
        app.state.db = await database.create_pool(dsn)

        # NATS
        app.state.nc = await messaging.connect(cfg.nats_url)

        # Adapters -> service
        repo = ItemPostgresRepository(app.state.db)
        publisher = NatsItemPublisher(app.state.nc)
        svc = ItemService(repo, publisher)
        app.state.svc = svc

        # Event subscriptions
        await _subscribe_nats(app.state.nc, svc, cfg.queue_group)

        # REST API
        app.include_router(ItemHandler(svc).router)

        log.info("app started", port=cfg.app_port, mode=cfg.app_mode)
        try:
            yield
        finally:
            await app.state.nc.drain()
            await app.state.db.close()
            log.info("app stopped")

    app = FastAPI(title=cfg.app_name, version="0.1.0", lifespan=lifespan)

    # Middleware chain. In Starlette the LAST added middleware is the
    # OUTERMOST, so CORS is added last (must be first, as in the Go version).
    app.add_middleware(LoggingMiddleware)
    app.add_middleware(MetricsMiddleware)
    app.add_middleware(ContentTypeMiddleware)
    app.add_middleware(MaxBodySizeMiddleware, max_bytes=1 << 20)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_allowed_origins,
        allow_methods=cfg.cors_allowed_methods,
        allow_headers=cfg.cors_allowed_headers,
        allow_credentials=cfg.cors_allow_credentials,
    )

    # Recovery: exceptions -> JSON error envelope
    httputil.register_exception_handlers(app)

    # Prometheus metrics endpoint
    app.add_route("/metrics", metrics_endpoint, methods=["GET"], include_in_schema=False)

    # Health endpoints
    @app.get("/admin/health/liveness", include_in_schema=False)
    async def liveness() -> dict:
        return httputil.envelope({"status": "ok"})

    @app.get("/admin/health/readiness", include_in_schema=False)
    async def readiness(request: Request) -> dict:
        try:
            await database.health_check(request.app.state.db)
        except Exception as exc:
            raise apperror.AppError(503, "database not ready", exc) from exc
        return httputil.envelope({"status": "ok"})

    return app


async def _subscribe_nats(nc: NatsClient, svc: ItemService, queue_group: str) -> None:
    """Wire NATS subscribers with queue-group load balancing."""

    async def on_order_created(msg) -> None:
        try:
            event = Event[OrderCreatedData].model_validate_json(msg.data)
            await svc.handle_order_created(event)
        except Exception as exc:
            log.error("handle order.created failed", error=str(exc))

    await nc.subscribe(Subjects.ORDER_CREATED, queue=queue_group, cb=on_order_created)

    async def on_get_item_by_id(msg) -> None:
        try:
            req = GetItemRequest.model_validate_json(msg.data)
            resp = await svc.handle_get_item_by_id(req)
            await msg.respond(resp.model_dump_json().encode())
        except Exception as exc:
            log.error("handle item.get_by_id failed", error=str(exc))
            await msg.respond(b'{"error":"not found"}')

    await nc.subscribe(Subjects.ITEM_GET_BY_ID, queue=queue_group, cb=on_get_item_by_id)

    async def on_external_create(msg) -> None:
        try:
            event = Event[ItemCreatedData].model_validate_json(msg.data)
            await svc.handle_external_create(event)
        except Exception as exc:
            log.error("handle item.external.create failed", error=str(exc))

    await nc.subscribe(Subjects.ITEM_EXTERNAL_CREATE, queue=queue_group, cb=on_external_create)

    log.info("nats subscriptions registered", queue_group=queue_group)
