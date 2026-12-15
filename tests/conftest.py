import asyncio
from uuid import UUID, uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fakeredis import FakeAsyncRedis
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.dependencies.database import AfterCommitDep, get_session
from app.main import app
from app.models.user import User
from app.services.redis import get_redis
from tests import BASE, PASSWORD


@pytest.fixture(scope="session")
def database():
    base = make_url(get_settings().database_url)
    name = "catalog_test_" + uuid4().hex[:12]
    url = base.set(database=name)

    async def execute(sql):
        admin = create_async_engine(
            base.set(database="postgres"), poolclass=NullPool, isolation_level="AUTOCOMMIT"
        )
        try:
            async with admin.connect() as conn:
                await conn.execute(text(sql))
        finally:
            await admin.dispose()

    asyncio.run(execute(f'CREATE DATABASE "{name}"'))
    try:
        config = Config("alembic.ini")
        config.attributes["database_url"] = url
        command.upgrade(config, "head")
        yield url
    finally:
        asyncio.run(execute(f'DROP DATABASE "{name}"'))


@pytest.fixture
async def db(database):
    engine = create_async_engine(database, poolclass=NullPool)
    async with engine.connect() as conn:
        outer = await conn.begin()
        async with AsyncSession(
            conn, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as session:
            yield session
        await outer.rollback()
    await engine.dispose()


@pytest.fixture
async def client(db, monkeypatch):
    async with FakeAsyncRedis() as redis:

        async def override_session(callbacks: AfterCommitDep):
            async with db.begin_nested():
                yield db
            for callback in callbacks:
                await callback()

        async def queued(*args):
            return True

        monkeypatch.setattr("app.routers.v1.auth.publish", queued)
        monkeypatch.setattr("app.routers.v1.exports.publish", queued)
        app.dependency_overrides[get_session] = override_session
        app.dependency_overrides[get_redis] = lambda: redis
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as api:
                yield api
        finally:
            app.dependency_overrides.clear()


@pytest.fixture
def account(client, db):

    async def create(username, role="user"):
        res = await client.post(
            BASE + "/auth/register", json={"username": username, "password": PASSWORD}
        )
        assert res.status_code == 201
        uid = res.json()["id"]
        if role != "user":
            user = await db.get(User, UUID(uid))
            user.role = role
            await db.flush()
        login = await client.post(
            BASE + "/auth/token", data={"username": username, "password": PASSWORD}
        )
        assert login.status_code == 200
        return uid, {"Authorization": "Bearer " + login.json()["access_token"]}

    return create


@pytest.fixture
async def owner(account):
    return (await account("seller"))[1]


@pytest.fixture
async def stranger(account):
    return (await account("reader"))[1]


@pytest.fixture
async def payload(client, owner):
    category = await client.post(BASE + "/categories", headers=owner, json={"name": "Книги"})
    assert category.status_code == 201
    return {"category_id": category.json()["id"], "name": "Атлас", "price": 150, "stock": 1}


@pytest.fixture
async def product(client, owner, payload):
    res = await client.post(BASE + "/products", headers=owner, json=payload)
    assert res.status_code == 201
    return res.json()
