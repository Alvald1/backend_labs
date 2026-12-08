from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    jwt_secret: SecretStr = Field(min_length=32)
    access_token_ttl_minutes: int = Field(default=60, ge=1, le=1440)
    refresh_token_ttl_days: int = Field(default=30, ge=1, le=365)

    storage_backend: Literal["memory", "database"] = "database"
    database_url: str = "postgresql+asyncpg://catalog:catalog@127.0.0.1:5434/catalog"
    sql_echo: bool = False
    max_product_stock: int = Field(default=1000, ge=1, le=1000000)


@lru_cache
def get_settings() -> Settings:
    return Settings()
