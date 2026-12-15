from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisSettings(BaseModel):
    url: str = "redis://127.0.0.1:6379/0"
    timeout: float = Field(0.5, gt=0)
    connect_timeout: float = Field(0.5, gt=0)
    cache_enabled: bool = True
    ttl: int = Field(60, gt=0)
    register_limit: int = Field(10, gt=0)
    register_window: int = Field(60, gt=0)
    login_limit: int = Field(5, gt=0)
    login_window: int = Field(60, gt=0)


class BrokerSettings(BaseModel):
    url: str = "amqp://guest:guest@127.0.0.1:5672//"
    cleanup_interval: int = Field(3600, gt=0)
    retention_hours: int = Field(24, gt=0)


class MailSettings(BaseModel):
    host: str = "127.0.0.1"
    port: int = 1025
    sender: str = "catalog@example.org"
    timeout: float = Field(3, gt=0)


class Settings(BaseSettings):
    redis: RedisSettings = Field(default_factory=RedisSettings)
    broker: BrokerSettings = Field(default_factory=BrokerSettings)
    mail: MailSettings = Field(default_factory=MailSettings)

    model_config = SettingsConfigDict(
        env_file=".env", env_nested_delimiter="__", extra="ignore", hide_input_in_errors=True
    )

    jwt_secret: SecretStr = Field(min_length=32)
    access_token_ttl_minutes: int = Field(default=60, ge=1, le=1440)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=365)

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    sentry_dsn: str = ""
    environment: str = "local"
    release: str = "catalog-lab08"
    metrics_host: str = "127.0.0.1"
    metrics_port: int = Field(9100, ge=1, le=65535)

    storage_backend: Literal["memory", "database"] = "database"
    database_url: str = "postgresql+asyncpg://catalog:catalog@127.0.0.1:5434/catalog"
    sql_echo: bool = False
    max_product_stock: int = Field(default=1000, ge=1, le=1000000)


@lru_cache
def get_settings() -> Settings:
    return Settings()
