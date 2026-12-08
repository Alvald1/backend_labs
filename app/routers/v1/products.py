from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.dependencies.auth import CurrentUser
from app.dependencies.services import get_product_service
from app.exceptions.handlers import ERROR_RESPONSES
from app.schemas.product import (
    ProductAccessWrite,
    ProductCondition,
    ProductCreate,
    ProductListItem,
    ProductRead,
    ProductReplace,
    ProductSort,
)
from app.use_cases.products import ProductService

Service = Annotated[ProductService, Depends(get_product_service)]

router = APIRouter(
    prefix="/api/v1/products",
    tags=["products"],
    responses={code: ERROR_RESPONSES[code] for code in (401, 405, 422)},
)


@router.get(
    "",
    response_model=list[ProductListItem],
    summary="Список товаров",
    description="Возвращает свои товары и товары с выданным доступом. "
    "Сначала фильтрует по состоянию и включительным границам обычной цены, "
    "затем сортирует по возрастанию и выбирает страницу. limit: 1–100, "
    "offset: от 0. Неверные параметры дают 422.",
)
async def list_products(
    service: Service,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    condition: ProductCondition | None = None,
    min_price: Annotated[float | None, Query(ge=0, allow_inf_nan=False)] = None,
    max_price: Annotated[float | None, Query(ge=0, allow_inf_nan=False)] = None,
    sort_by: ProductSort = ProductSort.NAME,
) -> list[ProductListItem]:
    items = await service.list_all(user, limit, offset, condition, min_price, max_price, sort_by)
    return [
        ProductListItem(**ProductRead.model_validate(product).model_dump(), access_level=level)
        for product, level in items
    ]


@router.post(
    "",
    response_model=ProductRead,
    status_code=201,
    summary="Создать товар",
    description="Создаёт товар с серверными id и seller_id. Отсутствующая категория "
    "даёт 404, неверные поля или скидка выше цены — 422. "
    "Дубликат или превышение лимита — 409.",
    responses={404: ERROR_RESPONSES[404], 409: ERROR_RESPONSES[409]},
)
async def create_product(
    service: Service,
    user: CurrentUser,
    payload: ProductCreate,
    response: Response,
) -> ProductRead:
    item = await service.create(payload, user)
    response.headers["Location"] = f"/api/v1/products/{item.id}"
    return ProductRead.model_validate(item)


@router.get(
    "/{product_id}",
    response_model=ProductRead,
    summary="Прочитать товар",
    description="Возвращает товар. Неизвестный UUID даёт 404, неверный формат — 422.",
    responses={404: ERROR_RESPONSES[404]},
)
async def get_product(service: Service, user: CurrentUser, product_id: UUID) -> ProductRead:
    item = await service.get(product_id, user)
    return ProductRead.model_validate(item)


@router.put(
    "/{product_id}",
    response_model=ProductRead,
    summary="Заменить товар",
    description="Заменяет все доступные для записи поля, сохраняя id и продавца. "
    "Пропущенная скидка станет null, состояние — new. Неизвестный товар "
    "или категория даёт 404, неверные данные — 422. Дубликат или превышение лимита — 409.",
    responses={404: ERROR_RESPONSES[404], 409: ERROR_RESPONSES[409]},
)
async def replace_product(
    service: Service, user: CurrentUser, product_id: UUID, payload: ProductReplace
) -> ProductRead:
    item = await service.replace(product_id, payload, user)
    return ProductRead.model_validate(item)


@router.delete(
    "/{product_id}",
    response_model=None,
    status_code=204,
    summary="Удалить товар",
    description="Удаляет товар вместе с отзывами. Неизвестный UUID даёт 404, неверный UUID — 422.",
    responses={404: ERROR_RESPONSES[404]},
)
async def delete_product(service: Service, user: CurrentUser, product_id: UUID) -> Response:
    await service.delete(product_id, user)
    return Response(status_code=204)


@router.put(
    "/{product_id}/access/{user_id}",
    status_code=204,
    summary="Выдать или изменить доступ к товару",
    responses={404: ERROR_RESPONSES[404]},
)
async def grant_access(
    service: Service,
    user: CurrentUser,
    product_id: UUID,
    user_id: UUID,
    payload: ProductAccessWrite,
) -> Response:
    await service.grant_access(product_id, user_id, payload.level, user)
    return Response(status_code=204)


@router.delete(
    "/{product_id}/access/{user_id}",
    status_code=204,
    summary="Отозвать доступ к товару",
    responses={404: ERROR_RESPONSES[404]},
)
async def revoke_access(
    service: Service, user: CurrentUser, product_id: UUID, user_id: UUID
) -> Response:
    await service.revoke_access(product_id, user_id, user)
    return Response(status_code=204)
