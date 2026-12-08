import argparse
import asyncio
import os
import sys
from getpass import getpass

from pydantic import TypeAdapter, ValidationError

from app.core.config import get_settings
from app.core.database import engine, session_factory
from app.exceptions.domain import UsernameTaken
from app.repositories.users import SqlAlchemyUserRepository
from app.schemas.auth import Registration, Username
from app.use_cases.auth import AuthService


async def create_admin(raw_username: str) -> str:
    settings = get_settings()
    if settings.storage_backend != "database":
        raise SystemExit(
            "Для создания постоянной учётной записи выберите STORAGE_BACKEND=database."
        )
    username = TypeAdapter(Username).validate_python(raw_username)
    async with session_factory() as session, session.begin():
        users = SqlAlchemyUserRepository(session)
        existing = await users.by_username(username)
        if existing is None:
            password = os.environ.get("ADMIN_PASSWORD")
            if password is None:
                if not sys.stdin.isatty():
                    raise SystemExit("Для запуска без терминала задайте ADMIN_PASSWORD.")
                password = getpass("Пароль администратора (8–128 символов): ")
            data = Registration(username=username, password=password)
            try:
                await AuthService(users, settings).register(data, role="admin")
                return "Администратор создан."
            except UsernameTaken:
                # Параллельный запуск успел создать запись с этим логином.
                existing = await users.by_username(username)
        if existing and existing.role == "admin" and existing.is_active:
            return "Активный администратор с таким логином уже существует."
        raise SystemExit("Логин занят другой учётной записью. Выберите другой логин.")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Создать первого администратора каталога")
    parser.add_argument("username", help="Логин администратора")
    args = parser.parse_args()
    try:
        print(await create_admin(args.username))
    except ValidationError:
        raise SystemExit("Некорректные данные. Логин — 1–64 символа, пароль — 8–128.") from None
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
