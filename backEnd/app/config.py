"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for DropFlow API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "DropFlow API"
    app_version: str = "0.2.0"
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    jwt_secret_key: str = "dropflow-dev-secret-key-change-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # "memory" keeps unit/BDD tests and CI fast without containers;
    # "oracle" persists orders in Oracle 21c XE (Docker stack).
    storage_backend: Literal["memory", "oracle"] = "memory"

    oracle_host: str = "oracle-xe"
    oracle_port: int = 1521
    oracle_service_name: str = "XEPDB1"
    oracle_user: str = "dropflow"
    oracle_password: str = ""
    oracle_pool_size: int = 10
    oracle_max_overflow: int = 20

    redis_host: str = "redis"
    redis_port: int = 6379
    redis_db: int = 0
    redis_ttl_seconds: int = 300
    public_tracking_base_url: str = "http://localhost:5173"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
