from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import session_factory


def after_commit() -> list[Callable[[], Awaitable[object]]]:
    return []


AfterCommitDep = Annotated[list, Depends(after_commit)]


async def get_session(
    callbacks: AfterCommitDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[AsyncSession | None]:
    if settings.storage_backend == "memory":
        yield None
    else:
        async with session_factory() as session, session.begin():
            yield session
    for callback in callbacks:
        await callback()
