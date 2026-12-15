from uuid import UUID, uuid4

import pytest

from app.models import Review, User
from tests import BASE


@pytest.mark.parametrize("method", ["GET", "PUT", "PATCH", "DELETE"])
async def test_private_review(client, db, product, owner, stranger, method):
    body = {"product_id": product["id"], "rating": 5}
    created = await client.post(BASE + "/reviews", headers=owner, json=body)
    rid = created.json()["id"]
    data = {**body, "rating": 3} if method in ("PATCH", "PUT") else None
    urls = [f"{BASE}/reviews/{rid}", f"{BASE}/reviews/{uuid4()}"]
    for url in urls:
        denied = await client.request(method, url, json=data, headers=stranger)
        assert denied.status_code == 404
        assert denied.json()["error"]["code"] == "object_not_found"
    assert (await db.get(Review, UUID(rid))).rating == 5
    assert (await client.get(BASE + "/reviews", headers=stranger)).json() == []


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
async def test_grants_require_owner(client, product, account, owner, method):
    uid, recipient = await account("recipient")
    _, other = await account("stranger")
    path = f"{BASE}/products/{product['id']}"
    granted = await client.put(f"{path}/access/{uid}", headers=owner, json={"level": "read"})
    assert granted.status_code == 204
    suffix = f"/access/{uid}"
    data = {"level": "edit"} if method == "PUT" else None
    for pid in (product["id"], str(uuid4())):
        denied = await client.request(
            method, f"{BASE}/products/{pid}" + suffix, headers=other, json=data
        )
        assert denied.status_code == 404
    assert (await client.get(path, headers=other)).status_code == 404
    listing = await client.get(BASE + "/products", headers=recipient)
    assert [(row["id"], row["access_level"]) for row in listing.json()] == [(product["id"], "read")]


@pytest.mark.parametrize("suffix", ["", "/file"])
async def test_private_export(client, owner, stranger, suffix):
    created = await client.post(BASE + "/exports", headers=owner)
    loc = created.headers["Location"]
    assert created.status_code == 202
    pending = await client.get(loc, headers=owner)
    assert pending.json()["status"] == "pending"
    assert pending.headers["Retry-After"] == "2"
    assert (await client.get(loc + "/file", headers=owner)).status_code == 409
    for url in (loc + suffix, f"{BASE}/exports/{uuid4()}" + suffix):
        assert (await client.get(url, headers=stranger)).status_code == 404
    assert (await client.get(loc, headers=owner)).json() == pending.json()


@pytest.mark.parametrize("method", ["PUT", "PATCH", "DELETE"])
async def test_category_changes_require_admin(client, owner, payload, method):
    url = f"{BASE}/categories/{payload['category_id']}"
    data = {"name": "Новая"} if method != "DELETE" else None
    denied = await client.request(method, url, headers=owner, json=data)
    assert denied.status_code == 403
    assert (await client.get(url)).json()["name"] == "Книги"


async def test_admin_permissions(client, db, account, product, payload):
    _, admin = await account("admin", role="admin")
    uid, _ = await account("member")
    prod = f"{BASE}/products/{product['id']}"
    assert (await client.get(prod, headers=admin)).status_code == 200
    assert (
        await client.put(prod, headers=admin, json={**payload, "name": "Карта"})
    ).status_code == 200
    category = f"{BASE}/categories/{payload['category_id']}"
    assert (await client.patch(category, headers=admin, json={"name": "Карты"})).status_code == 200
    promoted = await client.patch(f"{BASE}/users/{uid}/role", headers=admin, json={"role": "admin"})
    assert set(promoted.json()) == {"id", "username", "role", "is_active", "created_at"}
    assert (await db.get(User, UUID(uid))).role == "admin"
