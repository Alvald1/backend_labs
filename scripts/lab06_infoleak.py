"""Проверка утечки хеша пароля в ответе регистрации."""

import asyncio
from secrets import token_urlsafe
from uuid import uuid4

import httpx


async def main() -> None:
    username = f"leak-{uuid4()}"
    password = token_urlsafe(24)
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000", timeout=30, trust_env=False
    ) as client:
        response = await client.post(
            "/api/v1/auth/register", json={"username": username, "password": password}
        )
        response.raise_for_status()
        body = response.json()
        print(f"POST /api/v1/auth/register: {response.status_code}")
        print(f"username: {body['username']}")
        if "password_hash" in body:
            digest = body["password_hash"]
            print(f"password_hash: {digest[:9]}... length={len(digest)}")
        else:
            print("password_hash: отсутствует")


if __name__ == "__main__":
    asyncio.run(main())
