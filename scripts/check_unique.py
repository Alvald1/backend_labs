"""Проверка уникальности товаров в локальном приложении после миграций."""

import asyncio
from collections import Counter
from secrets import token_urlsafe
from uuid import uuid4

import httpx
from sqlalchemy import delete, func, select, text

from app.core.database import engine, session_factory
from app.models import Category, Product, ProductEvent
from app.models.user import User


async def main() -> None:
    category_id = uuid4()
    username = f"unique-{category_id}"
    password = token_urlsafe(24)
    async with session_factory.begin() as session:
        installed = await session.scalar(
            text(
                "SELECT EXISTS (SELECT FROM pg_constraint WHERE conrelid = 'products'::regclass "
                "AND conname = 'uq_products_seller_id_category_id_name' AND contype = 'u')"
            )
        )
        if not installed:
            raise SystemExit("Сначала примените миграции: uv run alembic upgrade head")
        session.add(Category(id=category_id, name="Проверка уникальности"))

    payload = {"category_id": str(category_id), "name": "Атлас", "price": 100, "stock": 1}
    test_products = select(Product.id).where(Product.category_id == category_id)
    try:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", trust_env=False) as client:
            registration = await client.post(
                "/api/v1/auth/register", json={"username": username, "password": password}
            )
            registration.raise_for_status()
            login = await client.post(
                "/api/v1/auth/token", data={"username": username, "password": password}
            )
            login.raise_for_status()
            client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
            responses = await asyncio.gather(
                *(client.post("/api/v1/products", json=payload) for _ in range(10))
            )
        codes = Counter(response.status_code for response in responses)
        async with session_factory() as session:
            count = await session.scalar(select(func.count()).select_from(test_products.subquery()))
        print(f"HTTP {dict(sorted(codes.items()))}, товаров: {count}, лишних: {max(0, count - 1)}")
        if codes != {201: 1, 409: 9} or count != 1:
            raise SystemExit("Нарушено ожидаемое правило")
        for response in responses:
            if response.status_code == 409 and response.json()["error"]["code"] != "conflict":
                raise SystemExit("Неверный формат отказа")
    finally:
        async with session_factory.begin() as session:
            await session.execute(
                delete(ProductEvent).where(ProductEvent.product_id.in_(test_products))
            )
            await session.execute(delete(Product).where(Product.category_id == category_id))
            await session.execute(delete(Category).where(Category.id == category_id))
            await session.execute(delete(User).where(User.username == username))
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
