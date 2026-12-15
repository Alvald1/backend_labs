from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from prometheus_client import start_http_server
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.database import engine
from app.core.logging import configure_logging
from app.core.monitoring import RequestContext, configure_sentry
from app.exceptions.domain import AppError
from app.exceptions.handlers import (
    ERROR_RESPONSES,
    domain_error_handler,
    http_error_handler,
    integrity_error_handler,
    validation_error_handler,
)
from app.routers.v1 import auth, categories, exports, products, reviews
from app.services.redis import get_redis

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(settings.log_level)
    configure_sentry(settings)
    server, thread = start_http_server(settings.metrics_port, addr=settings.metrics_host)
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
        await get_redis().aclose()
        await engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    title="Каталог товаров",
    version="0.5.0",
    description="Учебный API каталога товаров, категорий и отзывов. "
    "Для закрытых операций войдите через Authorize с логином и паролем.",
    openapi_tags=[
        {"name": "auth", "description": "Регистрация, вход, сессии и роли"},
        {"name": "categories", "description": "Категории каталога"},
        {"name": "products", "description": "Товары, цены и остатки"},
        {"name": "reviews", "description": "Отзывы покупателей о товарах"},
        {"name": "health", "description": "Проверка доступности приложения"},
    ],
)
app.add_middleware(RequestContext)
app.add_exception_handler(AppError, domain_error_handler)
app.add_exception_handler(IntegrityError, integrity_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_error_handler)
app.include_router(exports.router)
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(products.router)
app.include_router(reviews.router)


class HealthRead(BaseModel):
    status: str
    service: str
    version: str


@app.get(
    "/health",
    response_model=HealthRead,
    tags=["health"],
    summary="Проверить состояние",
    description="Возвращает состояние и версию работающего приложения.",
    responses={405: ERROR_RESPONSES[405]},
)
async def health() -> HealthRead:
    return HealthRead(status="ok", service="product-catalog", version="0.5.0")
