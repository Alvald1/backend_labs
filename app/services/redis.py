import hashlib
import logging
from functools import lru_cache

from fastapi import HTTPException
from pydantic import TypeAdapter, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.schemas.category import CategoryRead

log = logging.getLogger(__name__)
categories_json = TypeAdapter(list[CategoryRead])


@lru_cache
def get_redis() -> Redis:
    settings = get_settings().redis
    return Redis.from_url(
        settings.url,
        socket_timeout=settings.timeout,
        socket_connect_timeout=settings.connect_timeout,
    )


class CategoryCache:
    key = "catalog:categories:all"

    def __init__(self, client: Redis, ttl: int):
        self.client = client
        self.ttl = ttl

    async def get(self):
        try:
            value = await self.client.get(self.key)
            log.info("category_cache_miss" if value is None else "category_cache_hit")
            return None if value is None else categories_json.validate_json(value)
        except (RedisError, ValidationError):
            log.warning("category_cache_unavailable")
            return None

    async def set(self, categories: list[CategoryRead]):
        try:
            await self.client.set(self.key, categories_json.dump_json(categories), ex=self.ttl)
        except RedisError:
            log.warning("category_cache_write_failed")

    async def invalidate(self):
        try:
            await self.client.delete(self.key)
        except RedisError:
            log.warning("category_cache_invalidation_failed")


class RateLimited(HTTPException):
    code = "rate_limited"

    def __init__(self, seconds: int):
        super().__init__(
            429, "Слишком много попыток", headers={"Retry-After": str(max(1, seconds))}
        )


class Attempts:
    def __init__(self, client: Redis, scope: str, limit: int, window: int):
        self.client, self.scope = client, scope
        self.limit, self.window = limit, window

    def key(self, subject: str) -> str:
        digest = hashlib.sha256(subject.encode()).hexdigest()
        return f"catalog:{self.scope}:{digest}"

    async def count(self, subject: str):
        key = self.key(subject)
        try:
            async with self.client.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, self.window, nx=True)
                pipe.ttl(key)
                count, _, ttl = await pipe.execute()
        except RedisError:
            log.warning("rate_limit_unavailable")
            return
        if count > self.limit:
            raise RateLimited(ttl)

    async def reset(self, subject: str):
        try:
            await self.client.delete(self.key(subject))
        except RedisError:
            log.warning("rate_limit_reset_failed")
