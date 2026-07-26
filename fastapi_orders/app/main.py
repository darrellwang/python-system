"""FastAPI application entrypoint."""
from fastapi import FastAPI

from .database import Base, engine
from .config import settings
from .routers import orders, products

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.include_router(products.router)
app.include_router(orders.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "app": settings.app_name}
