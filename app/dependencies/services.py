from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.dependencies.auth import get_user_repository
from app.dependencies.database import AfterCommitDep
from app.dependencies.limits import RedisDep
from app.dependencies.repositories import (
    get_category_repository,
    get_product_repository,
    get_review_repository,
)
from app.repositories.categories import CategoryRepository
from app.repositories.products import ProductRepository
from app.repositories.reviews import ReviewRepository
from app.repositories.users import UserRepository
from app.services.redis import CategoryCache
from app.use_cases.categories import CategoryService
from app.use_cases.products import ProductService
from app.use_cases.reviews import ReviewService


def get_category_service(
    client: RedisDep,
    callbacks: AfterCommitDep,
    settings: Annotated[Settings, Depends(get_settings)],
    categories: Annotated[CategoryRepository, Depends(get_category_repository)],
    products: Annotated[ProductRepository, Depends(get_product_repository)],
) -> CategoryService:
    cache = (
        CategoryCache(client, settings.redis.ttl)
        if settings.redis.cache_enabled and settings.storage_backend == "database"
        else None
    )
    return CategoryService(categories, products, cache, callbacks)


def get_product_service(
    products: Annotated[ProductRepository, Depends(get_product_repository)],
    categories: Annotated[CategoryRepository, Depends(get_category_repository)],
    users: Annotated[UserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ProductService:
    return ProductService(products, categories, users, settings.max_product_stock)


def get_review_service(
    reviews: Annotated[ReviewRepository, Depends(get_review_repository)],
    products: Annotated[ProductService, Depends(get_product_service)],
) -> ReviewService:
    return ReviewService(reviews, products)
