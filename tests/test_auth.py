from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
import pytest

from app.core.config import get_settings
from app.models import User
from tests import BASE, PASSWORD


@pytest.mark.parametrize(("field", "value"), [("role", "admin"), ("is_active", False)])
async def test_server_owned_fields(client, field, value):
    res = await client.post(
        BASE + "/auth/register", json={"username": "new", "password": PASSWORD, field: value}
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize("case", ["missing", "expired", "other_key", "disabled"])
async def test_token_rejected(client, db, account, case):
    uid, headers = await account("member")
    if case == "missing":
        headers = {}
    elif case == "disabled":
        user = await db.get(User, UUID(uid))
        user.is_active = False
        await db.flush()
    else:
        key = get_settings().jwt_secret.get_secret_value()
        claims = jwt.decode(
            headers["Authorization"].split()[1],
            key,
            algorithms=["HS256"],
            audience="product-catalog",
        )
        if case == "expired":
            claims["exp"] = datetime.now(UTC) - timedelta(seconds=1)
        else:
            key = "test-key-with-at-least-thirty-two-characters"
        headers = {"Authorization": "Bearer " + jwt.encode(claims, key, algorithm="HS256")}

    denied = await client.get(BASE + "/products", headers=headers)
    assert denied.status_code == 401
    assert denied.headers["WWW-Authenticate"] == "Bearer"


async def test_login_lockout(client, account):
    await account("member")

    async def login(name, pwd):
        return await client.post(BASE + "/auth/token", data={"username": name, "password": pwd})

    for _ in range(get_settings().redis.login_limit):
        existing = await login("member", "incorrect-password")
        missing = await login("absent", "incorrect-password")
        assert existing.status_code == missing.status_code == 401
        assert existing.json()["error"]["message"] == missing.json()["error"]["message"]
    for name in ("member", "absent"):
        denied = await login(name, PASSWORD)
        assert denied.status_code == 429
        assert int(denied.headers["Retry-After"]) > 0
