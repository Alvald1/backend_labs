from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import LoginSession, User


class UserRepository(Protocol):
    async def get(self, user_id: UUID) -> User | None: ...
    async def by_username(self, username: str) -> User | None: ...
    async def add(self, user: User) -> bool: ...
    async def add_login(self, login: LoginSession) -> None: ...
    async def get_login(self, login_id: UUID, *, lock: bool = False) -> LoginSession | None: ...


class SqlAlchemyUserRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def by_username(self, username: str) -> User | None:
        return await self._session.scalar(select(User).where(func.lower(User.username) == username))

    async def add(self, user: User) -> bool:
        statement = (
            insert(User)
            .values(
                id=user.id,
                username=user.username,
                email=user.email,
                password_hash=user.password_hash,
                role=user.role,
                is_active=user.is_active,
                created_at=user.created_at,
            )
            .on_conflict_do_nothing(index_elements=[func.lower(User.username)])
            .returning(User.id)
        )
        return await self._session.scalar(statement) is not None

    async def add_login(self, login: LoginSession) -> None:
        self._session.add(login)
        await self._session.flush()

    async def get_login(self, login_id: UUID, *, lock: bool = False) -> LoginSession | None:
        statement = select(LoginSession).where(LoginSession.id == login_id)
        if lock:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return await self._session.scalar(statement)


class MemoryUserRepository:
    def __init__(self):
        self._users: dict[UUID, User] = {}
        self._logins: dict[UUID, LoginSession] = {}

    async def get(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    async def by_username(self, username: str) -> User | None:
        return next((u for u in self._users.values() if u.username == username), None)

    async def add(self, user: User) -> bool:
        if await self.by_username(user.username):
            return False
        self._users[user.id] = user
        return True

    async def add_login(self, login: LoginSession) -> None:
        self._logins[login.id] = login

    async def get_login(self, login_id: UUID, *, lock: bool = False) -> LoginSession | None:
        return self._logins.get(login_id)
