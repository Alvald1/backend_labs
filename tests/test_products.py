from uuid import UUID

import pytest

from app.models import Product
from tests import BASE


async def test_product_lifecycle(client, db, owner, payload):
    created = await client.post(BASE + "/products", headers=owner, json=payload)
    assert created.status_code == 201
    uid = UUID(created.json()["id"])
    path = created.headers["Location"]
    assert path == f"{BASE}/products/{uid}"
    assert (await db.get(Product, uid)).name == "Атлас"

    read = await client.get(path, headers=owner)
    assert read.json() == created.json()
    changed = await client.put(path, headers=owner, json={**payload, "discount_price": 120})
    assert changed.status_code == 200
    assert changed.json()["effective_price"] == 120
    assert (await db.get(Product, uid)).effective_price == 120

    deleted = await client.delete(path, headers=owner)
    assert (deleted.status_code, deleted.content) == (204, b"")
    assert await db.get(Product, uid) is None


@pytest.mark.parametrize(
    ("stock", "status", "code"),
    [
        (0, 201, None),
        (1000, 201, None),
        (1001, 409, "stock_limit_exceeded"),
        (-1, 422, "validation_error"),
    ],
)
async def test_stock_boundary(client, owner, payload, stock, status, code):
    res = await client.post(BASE + "/products", headers=owner, json={**payload, "stock": stock})
    assert res.status_code == status
    if code:
        assert res.json()["error"]["code"] == code


@pytest.mark.parametrize(
    ("fields", "status"),
    [
        ({"name": "a" * 100}, 201),
        ({"name": "a" * 101}, 422),
        ({"name": " "}, 422),
        ({"price": 0}, 422),
        ({"discount_price": 150}, 201),
        ({"discount_price": 151}, 422),
        ({"category_id": "invalid-uuid"}, 422),
        ({"condition": "used"}, 201),
        ({"condition": "bad"}, 422),
    ],
)
async def test_product_fields(client, owner, payload, fields, status):
    res = await client.post(BASE + "/products", headers=owner, json={**payload, **fields})
    assert res.status_code == status
