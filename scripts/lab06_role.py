"""Проверка отсутствия проверки прав на изменение роли."""

import asyncio
from secrets import token_urlsafe
from uuid import uuid4

import httpx


async def register_and_login(client: httpx.AsyncClient, prefix: str) -> tuple[str, str]:
    username = f"{prefix}-{uuid4()}"
    password = token_urlsafe(24)
    registration = await client.post(
        "/api/v1/auth/register", json={"username": username, "password": password}
    )
    registration.raise_for_status()
    user_id = registration.json()["id"]
    login = await client.post(
        "/api/v1/auth/token", data={"username": username, "password": password}
    )
    login.raise_for_status()
    return user_id, login.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def main() -> None:
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000", timeout=30, trust_env=False
    ) as client:
        owner_id, owner_token = await register_and_login(client, "role-owner")
        attacker_id, attacker_token = await register_and_login(client, "role-attacker")

        category = await client.post(
            "/api/v1/categories",
            headers=bearer(owner_token),
            json={"name": "Роли", "description": "Проверка изменения роли"},
        )
        category.raise_for_status()
        category_id = category.json()["id"]
        product = await client.post(
            "/api/v1/products",
            headers=bearer(owner_token),
            json={"category_id": category_id, "name": "Справочник", "price": 500, "stock": 1},
        )
        product.raise_for_status()
        product_id = product.json()["id"]

        promotion = await client.patch(
            f"/api/v1/users/{attacker_id}/role",
            headers=bearer(attacker_token),
            json={"role": "admin"},
        )
        print(f"PATCH собственной роли: {promotion.status_code}")
        if promotion.is_success:
            print(f"Ответ сервера: {promotion.json()['role']}")
        else:
            print(f"Тело ответа: {promotion.json()['error']['code']}")

        access = await client.get(
            f"/api/v1/products/{product_id}", headers=bearer(attacker_token)
        )
        print(f"GET чужого товара после попытки: {access.status_code}")

        await client.delete(
            f"/api/v1/products/{product_id}", headers=bearer(owner_token)
        )
        print("Товар удалён владельцем")


if __name__ == "__main__":
    asyncio.run(main())
