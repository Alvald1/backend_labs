from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.security import read_token
from app.dependencies.database import get_session
from app.models.user import LoginSession, User
from app.repositories.users import MemoryUserRepository, SqlAlchemyUserRepository, UserRepository
from app.use_cases.auth import AuthService

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")
memory_users = MemoryUserRepository()


def get_user_repository(
    session: Annotated[AsyncSession | None, Depends(get_session)],
) -> UserRepository:
    return memory_users if session is None else SqlAlchemyUserRepository(session)


def get_auth_service(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    return AuthService(users, settings)


Auth = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_login(
    token: Annotated[str, Depends(oauth2)], auth: Auth
) -> tuple[User, LoginSession]:
    identity = read_token(token, "access", auth.settings)
    return await auth.active_login(identity)


CurrentLogin = Annotated[tuple[User, LoginSession], Depends(get_current_login)]


async def get_current_user(current: CurrentLogin) -> User:
    return current[0]


CurrentUser = Annotated[User, Depends(get_current_user)]
