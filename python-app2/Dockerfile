# syntax=docker/dockerfile:1
# Build context must be the REPOSITORY ROOT (shared workspace packages are COPYed).

# ---------- builder ----------
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY . .
RUN uv sync --frozen --no-dev --package python-app2

# ---------- runtime ----------
FROM python:3.12-slim-bookworm
RUN useradd --create-home appuser
WORKDIR /app
COPY --from=builder /app /app
ENV PATH="/app/.venv/bin:$PATH" \
    APP_MODE=PROD \
    APP_PORT=8081
USER appuser
EXPOSE 8081

# Run migrations inside the container with:
#   python -m alembic -c python-app2/alembic.ini upgrade head
CMD ["python", "-m", "python_app2.main"]
