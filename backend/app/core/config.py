"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration; never hardcode production secrets."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "EcoLedger API"
    app_version: str = "0.1.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    database_url: str = Field(
        default="postgresql+psycopg://ecoledger:dev_only_password@127.0.0.1:5433/ecoledger",
        description="SQLAlchemy PostgreSQL connection string for application runtime.",
    )
    db_echo: bool = False
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=50)

    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Option B auth settings (enforced on protected routes in Stage 2+)
    auth_jwt_issuer: str = ""
    auth_jwt_audience: str = "authenticated"
    auth_jwks_url: str = ""
    auth_jwt_algorithms: list[str] = Field(default_factory=lambda: ["ES256", "RS256"])

    # Private document storage bounds
    local_storage_root: str = "./.local_storage"
    max_upload_bytes: int = Field(default=8 * 1024 * 1024, ge=1024)
    max_pdf_pages: int = Field(default=20, ge=1, le=200)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance for dependency injection."""
    return Settings()
