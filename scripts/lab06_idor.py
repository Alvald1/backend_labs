"""Проверка IDOR в доступе к чужому товару."""

import asyncio
from secrets import token_urlsafe
from uuid import uuid4

import httpx


async def register_and_login(client: httpx.AsyncClient, prefix: str) -> str:
    username = f"{prefix}-{uuid4()}"
    password = token_urlsafe(24)
    registration = await client.post(
        "/api/v1/auth/register", json={"username": username, "password": password}
    )
    registration.raise_for_status()
    login = await client.post(
        "/api/v1/auth/token", data={"username": username, "password": password}
    )
    login.raise_for_status()
    return login.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def main() -> None:
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000", timeout=30, trust_env=False
    ) as client:
        owner_token = await register_and_login(client, "idor-owner")
        attacker_token = await register_and_login(client, "idor-attacker")

        category = (
            await client.post(
                "/api/v1/categories",
                headers=bearer(owner_token),
                json={"name": "IDOR", "description": "Проверка доступа к товару"},
            )
        )
        category.raise_for_status()
        category_id = category.json()["id"]
        original = {
            "category_id": category_id,
            "name": "Атлас",
            "price": 100,
            "stock": 1,
        }
        product = await client.post(
            "/api/v1/products", headers=bearer(owner_token), json=original
        )
        product.raise_for_status()
        product_id = product.json()["id"]

        attempt_headers = bearer(attacker_token)
        response = await client.get(f"/api/v1/products/{product_id}", headers=attempt_headers)
        print(f"GET чужого товара: {response.status_code}")
        if response.is_success:
            print(f"Название, полученное атакующим: {response.json()['name']}")

        changed = {**original, "name": "Чужой атлас"}
        response = await client.put(
            f"/api/v1/products/{product_id}", headers=attempt_headers, json=changed
        )
        print(f"PUT чужого товара: {response.status_code}")

        owner_view = await client.get(
            f"/api/v1/products/{product_id}", headers=bearer(owner_token)
        )
        print(f"GET товара владельцем после попытки: {owner_view.status_code}")
        if owner_view.is_success:
            print(f"Название товара у владельца: {owner_view.json()['name']}")

        await client.delete(
            f"/api/v1/products/{product_id}", headers=bearer(owner_token)
        )
        await client.delete(
            f"/api/v1/categories/{category_id}", headers=bearer(owner_token)
        )


if __name__ == "__main__":
    asyncio.run(main())
