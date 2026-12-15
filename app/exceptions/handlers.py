from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id
from app.exceptions import domain
from app.schemas.error import ErrorBody, ErrorDetail, ErrorResponse

ERROR_RESPONSES = {
    code: {"model": ErrorResponse, "description": message}
    for code, message in {
        401: "Требуется действительный токен",
        403: "Недостаточно прав",
        404: "Объект не найден",
        405: "Метод не поддерживается",
        409: "Конфликт данных",
        422: "Ошибка в полях запроса",
        429: "Слишком много попыток",
        500: "Внутренняя ошибка",
    }.items()
}

STATUS = {
    domain.Unauthorized: 401,
    domain.Forbidden: 403,
    domain.NotFound: 404,
    domain.DuplicateProduct: 409,
    domain.StockLimitExceeded: 409,
    domain.CategoryNotEmpty: 409,
    domain.UsernameTaken: 409,
    domain.RateLimited: 429,
    domain.ExportNotReady: 409,
    domain.ExportUnavailable: 503,
}


def error_response(status_code, code, message, details=None, headers=None):
    body = ErrorBody(code=code, message=message, request_id=request_id.get(), details=details)
    return JSONResponse(
        status_code=status_code,
        content={"error": body.model_dump(exclude_none=True)},
        headers=headers,
    )


def domain_response(exc):
    headers = None
    if isinstance(exc, domain.Unauthorized):
        headers = {"WWW-Authenticate": "Bearer"}
    elif isinstance(exc, domain.RateLimited):
        headers = {"Retry-After": str(exc.seconds)}
    return error_response(STATUS[type(exc)], exc.code, str(exc), headers=headers)


async def domain_error_handler(request: Request, exc: domain.AppError):
    return domain_response(exc)


async def validation_error_handler(request: Request, exc: RequestValidationError):
    details = []
    for error in exc.errors():
        loc = error["loc"]
        # Имя лишнего поля и присланное значение задаёт клиент.
        if error["type"] == "extra_forbidden":
            loc = (*loc[:-1], "extra")
        details.append(
            ErrorDetail(
                field=".".join(map(str, loc)), rule=error["type"], message="Поле не прошло проверку"
            )
        )
    return error_response(422, "validation_error", "Проверьте поля и формат запроса", details)


async def http_error_handler(request: Request, exc: StarletteHTTPException):
    codes = {401: "unauthorized", 404: "route_not_found", 405: "method_not_allowed"}
    return error_response(
        exc.status_code,
        codes.get(exc.status_code, "http_error"),
        str(exc.detail),
        headers=exc.headers,
    )


async def integrity_error_handler(request: Request, exc: IntegrityError):
    if (
        getattr(exc.orig.__cause__, "constraint_name", None)
        == "uq_products_seller_id_category_id_name"
    ):
        return domain_response(domain.DuplicateProduct())
    if getattr(exc.orig, "sqlstate", None) == "23503":
        return error_response(409, "related_objects", "Объект связан с другими записями")
    raise exc
