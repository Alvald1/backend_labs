from typing import Annotated

from fastapi import Depends, Request
from redis.asyncio import Redis

from app.core.config import get_settings
from app.services.redis import Attempts, get_redis

RedisDep = Annotated[Redis, Depends(get_redis)]


def login_guard(client: RedisDep) -> Attempts:
    config = get_settings().redis
    return Attempts(client, "login", config.login_limit, config.login_window)


async def limit_registration(request: Request, client: RedisDep):
    config = get_settings().redis
    attempts = Attempts(client, "register", config.register_limit, config.register_window)
    await attempts.count(request.client.host if request.client else "unknown")
