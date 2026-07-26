"""Composition root: wires dependencies and builds the FastAPI app.

Mirrors golang-app2/internal/app/app.go.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from nats.aio.client import Client as NatsClient

from python_app2.adapters.messaging import NatsOrderPublisher
from python_app2.adapters.repository import OrderPostgresRepository
from python_app2.client import ItemClient
from python_app2.config import AppConfig
from python_app2.ports.http import OrderHandler
from python_app2.service import OrderService
from python_commons import apperror, database, httputil, messaging
from python_commons.metrics import metrics_endpoint
from python_commons.middleware import (
    ContentTypeMiddleware,
    LoggingMiddleware,
    MaxBodySizeMiddleware,
    MetricsMiddleware,
    RequestIDMiddleware,
)
from python_events import Event, ItemDeletedData, ItemUpdatedData, Subjects

log = structlog.get_logger("python-app2")


def create_app(cfg: AppConfig) -> FastAPI:
    """Build the FastAPI application with all wiring."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # DB
        dsn = database.build_dsn(cfg.db_host, cfg.db_port, cfg.db_user, cfg.db_password, cfg.db_name, cfg.db_sslmode)
        app.state.db = await database.create_pool(dsn)

        # NATS (with retry)
        app.state.nc = await messaging.connect(cfg.nats_url)

        # Adapters -> service
        repo = OrderPostgresRepository(app.state.db)
        publisher = NatsOrderPublisher(app.state.nc)
        item_client = ItemClient(cfg.item_service_url)
        svc = OrderService(repo, publisher, item_client)
        app.state.svc = svc
        app.state.item_client = item_client

        # Event subscriptions
        await _subscribe_nats(app.state.nc, svc, cfg.queue_group)

        # REST API
        app.include_router(OrderHandler(svc).router)

        log.info("app started", port=cfg.app_port, mode=cfg.app_mode)
        try:
            yield
        finally:
            await item_client.aclose()
            await app.state.nc.drain()
            await app.state.db.close()
            log.info("app stopped")

    app = FastAPI(title=cfg.app_name, version="0.1.0", lifespan=lifespan)

    # Middleware chain (LAST added = OUTERMOST; CORS must be first).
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


async def _subscribe_nats(nc: NatsClient, svc: OrderService, queue_group: str) -> None:
    """Wire NATS subscribers with queue-group load balancing."""

    async def on_item_deleted(msg) -> None:
        try:
            event = Event[ItemDeletedData].model_validate_json(msg.data)
            await svc.handle_item_deleted(event)
        except Exception as exc:
            log.error("handle item.deleted failed", error=str(exc))

    await nc.subscribe(Subjects.ITEM_DELETED, queue=queue_group, cb=on_item_deleted)

    async def on_item_updated(msg) -> None:
        try:
            event = Event[ItemUpdatedData].model_validate_json(msg.data)
            await svc.handle_item_updated(event)
        except Exception as exc:
            log.error("handle item.updated failed", error=str(exc))

    await nc.subscribe(Subjects.ITEM_UPDATED, queue=queue_group, cb=on_item_updated)

    log.info("nats subscriptions registered", queue_group=queue_group)
