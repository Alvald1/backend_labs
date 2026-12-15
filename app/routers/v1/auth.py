from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.security import OAuth2PasswordRequestForm

from app.core.security import read_token
from app.dependencies.auth import Auth, CurrentLogin, CurrentUser
from app.dependencies.database import AfterCommitDep
from app.dependencies.limits import limit_registration, login_guard
from app.exceptions.domain import Unauthorized
from app.exceptions.handlers import ERROR_RESPONSES, error_response
from app.schemas.auth import RefreshRequest, Registration, RoleUpdate, TokenPair, UserRead
from app.services.redis import Attempts
from app.tasks.queue import publish

router = APIRouter(prefix="/api/v1", tags=["auth"], responses={422: ERROR_RESPONSES[422]})


@router.post(
    "/auth/register",
    dependencies=[Depends(limit_registration)],
    status_code=201,
    response_model=UserRead,
    summary="Зарегистрироваться",
    responses={409: ERROR_RESPONSES[409]},
)
async def register(payload: Registration, auth: Auth, callbacks: AfterCommitDep) -> UserRead:
    user = await auth.register(payload)
    if user.email and auth.settings.storage_backend == "database":
        callbacks.append(lambda: publish("catalog.welcome", user.id))
    return UserRead.model_validate(user)


@router.post(
    "/auth/token",
    response_model=TokenPair,
    summary="Войти по паролю",
    responses={401: ERROR_RESPONSES[401]},
)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    auth: Auth,
    guard: Annotated[Attempts, Depends(login_guard)],
) -> TokenPair:
    username = form.username.strip().lower()
    await guard.count(username)
    pair = await auth.login(username, form.password)
    await guard.reset(username)
    return pair


@router.post(
    "/auth/refresh",
    response_model=TokenPair,
    summary="Обменять refresh-токен",
    responses={401: ERROR_RESPONSES[401]},
)
async def refresh(payload: RefreshRequest, auth: Auth) -> TokenPair | Response:
    identity = read_token(payload.refresh_token.get_secret_value(), "refresh", auth.settings)
    pair = await auth.refresh(identity)
    if pair is None:
        # Обычный выход из зависимости сессии БД фиксирует отзыв до отправки ответа.
        exc = Unauthorized()
        return error_response(401, "unauthorized", exc.detail, headers=exc.headers)
    return pair


@router.post(
    "/auth/logout",
    status_code=204,
    summary="Завершить текущую сессию",
    responses={401: ERROR_RESPONSES[401]},
)
async def logout(current: CurrentLogin, auth: Auth) -> Response:
    _, session = current
    auth.logout(session)
    return Response(status_code=204)


@router.patch(
    "/users/{user_id}/role",
    response_model=UserRead,
    summary="Изменить роль пользователя",
    responses={code: ERROR_RESPONSES[code] for code in (401, 403, 404)},
)
async def change_role(
    user_id: UUID, payload: RoleUpdate, current: CurrentUser, auth: Auth
) -> UserRead:
    return UserRead.model_validate(await auth.set_role(current, user_id, payload.role))
