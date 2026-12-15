from uuid import UUID, uuid4

import pytest

from app.models import Product, User
from tests import BASE, PASSWORD


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
async def test_private_product(client, db, product, payload, stranger, method):
    url = BASE + "/products/"
    body = {**payload, "name": "Изменение"} if method == "PUT" else None
    other = await client.request(method, url + product["id"], headers=stranger, json=body)
    missing = await client.request(method, url + str(uuid4()), headers=stranger, json=body)
    assert other.status_code == missing.status_code == 404
    assert other.json()["error"]["code"] == missing.json()["error"]["code"] == "object_not_found"
    assert other.json()["error"]["message"] == missing.json()["error"]["message"]
    assert (await db.get(Product, UUID(product["id"]))).name == "Атлас"
    assert (await client.get(BASE + "/products", headers=stranger)).json() == []


async def test_role_change_requires_admin(client, db, account):
    uid, headers = await account("member")
    res = await client.patch(f"{BASE}/users/{uid}/role", headers=headers, json={"role": "admin"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"
    assert (await db.get(User, UUID(uid))).role == "user"


async def test_registration_public_fields(client):
    res = await client.post(
        BASE + "/auth/register",
        json={"username": "member", "password": PASSWORD, "email": "student@example.org"},
    )
    assert res.status_code == 201
    assert set(res.json()) == {"id", "username", "role", "is_active", "created_at"}
