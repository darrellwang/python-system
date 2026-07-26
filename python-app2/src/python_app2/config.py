"""Environment-variable based configuration for the order service.

Mirrors golang-app2/internal/config. Defaults match docker-compose.yml.
"""

import sys
from typing import Any

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Matches docker-compose.yml for local development only.
DEFAULT_DEV_DB_PASSWORD = "app2_password"


class AppConfig(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False, extra="ignore")

    app_port: int = 8081
    app_mode: str = "DEV"  # "DEV" or "PROD"
    app_name: str = "python-app2"
    log_level: str = "info"

    db_host: str = "localhost"
    db_port: int = 5433
    db_user: str = "app2_user"
    db_name: str = "app2_db"
    db_password: str = DEFAULT_DEV_DB_PASSWORD
    db_sslmode: str = "disable"

    nats_url: str = "nats://localhost:4222"
    queue_group: str = "python-app2-queue"

    item_service_url: str = "http://localhost:8080"

    auth_enabled: bool = False
    jwt_secret: str = "dev-only-change-me"

    otel_enabled: bool = False
    otel_exporter_endpoint: str = ""

    tls_enabled: bool = False
    tls_cert_file: str = ""
    tls_key_file: str = ""

    cors_allowed_origins: list[str] = ["*"]
    cors_allowed_methods: list[str] = ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
    cors_allowed_headers: list[str] = ["*"]
    cors_allow_credentials: bool = False

    @field_validator("cors_allowed_origins", "cors_allowed_methods", "cors_allowed_headers", mode="before")
    @classmethod
    def _split_csv(cls, value: Any) -> Any:
        """Accept comma-separated env values for lists."""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def _warn_insecure_prod_defaults(self) -> "AppConfig":
        if self.app_mode.upper() != "PROD":
            return self
        if self.db_password == DEFAULT_DEV_DB_PASSWORD:
            print(
                "WARNING: using the default development DB password in PROD mode — set DB_PASSWORD to a strong secret.",
                file=sys.stderr,
            )
        if "*" in self.cors_allowed_origins:
            print(
                "WARNING: CORS_ALLOWED_ORIGINS is '*' in PROD mode — "
                "set explicit origins to prevent cross-origin abuse.",
                file=sys.stderr,
            )
        if "*" in self.cors_allowed_headers:
            print(
                "WARNING: CORS_ALLOWED_HEADERS is '*' in PROD mode — set explicit headers.",
                file=sys.stderr,
            )
        if not self.auth_enabled:
            print(
                "WARNING: AUTH_ENABLED is false in PROD mode — REST APIs are open.",
                file=sys.stderr,
            )
        elif self.jwt_secret == "dev-only-change-me":
            print(
                "WARNING: using the default JWT_SECRET in PROD mode — set a strong secret.",
                file=sys.stderr,
            )
        return self
