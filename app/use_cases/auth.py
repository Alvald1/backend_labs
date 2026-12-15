from asyncio import to_thread
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.core.config import Settings
from app.core.permissions import has_permission
from app.core.security import TokenIdentity, issue_tokens, password_hasher
from app.exceptions.domain import Forbidden, NotFound, Unauthorized, UsernameTaken
from app.models.user import LoginSession, User
from app.repositories.users import UserRepository
from app.schemas.auth import Registration, Role, TokenPair

# Проверка неизвестного логина тоже выполняет один расчёт Argon2.
_DUMMY_HASH = password_hasher.hash("dummy-password")


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings):
        self.users = users
        self.settings = settings

    async def register(self, data: Registration, *, role: Role = "user") -> User:
        user = User(
            id=uuid4(),
            username=data.username,
            email=data.email,
            password_hash=await to_thread(password_hasher.hash, data.password.get_secret_value()),
            role=role,
            is_active=True,
            created_at=datetime.now(UTC),
        )
        if not await self.users.add(user):
            raise UsernameTaken()
        return user

    async def login(self, username: str, password: str) -> TokenPair:
        username = username.strip().lower()
        user = None
        if 1 <= len(username) <= 64 and "\x00" not in username:
            user = await self.users.by_username(username)
        if not 8 <= len(password) <= 128:
            raise Unauthorized()
        stored_hash = user.password_hash if user and user.is_active else _DUMMY_HASH
        matches = await to_thread(password_hasher.verify, password, stored_hash)
        if not matches or user is None or not user.is_active:
            raise Unauthorized()
        login = LoginSession(
            id=uuid4(),
            user_id=user.id,
            refresh_jti=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=self.settings.refresh_token_ttl_days),
        )
        await self.users.add_login(login)
        return issue_tokens(login, self.settings)

    async def active_login(
        self, identity: TokenIdentity, *, lock: bool = False
    ) -> tuple[User, LoginSession]:
        login = await self.users.get_login(identity.sid, lock=lock)
        if (
            login is None
            or login.user_id != identity.sub
            or login.revoked_at is not None
            or login.expires_at <= datetime.now(UTC)
        ):
            raise Unauthorized()
        user = await self.users.get(identity.sub)
        if user is None or not user.is_active:
            raise Unauthorized()
        return user, login

    async def refresh(self, identity: TokenIdentity) -> TokenPair | None:
        _, login = await self.active_login(identity, lock=True)
        if login.refresh_jti != identity.jti:
            self.logout(login)
            return None
        login.refresh_jti = uuid4()
        return issue_tokens(login, self.settings)

    @staticmethod
    def logout(login: LoginSession) -> None:
        login.revoked_at = datetime.now(UTC)

    async def set_role(self, current_user: User, target_id: UUID, role: Role) -> User:
        if not has_permission(current_user, "manage_roles"):
            raise Forbidden()
        target = await self.users.get(target_id)
        if target is None:
            raise NotFound("Пользователь")
        target.role = role
        return target
