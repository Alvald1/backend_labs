"""Ошибки предметной области. HTTP-статусы задают обработчики API."""


class AppError(Exception):
    code: str
    message: str

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)


class NotFound(AppError):
    code = "object_not_found"

    def __init__(self, entity: str):
        super().__init__(f"{entity} не найден(а)")


class DuplicateProduct(AppError):
    code = "duplicate_product"
    message = "У продавца уже есть товар с таким названием в этой категории"


class StockLimitExceeded(AppError):
    code = "stock_limit_exceeded"

    def __init__(self, limit: int):
        super().__init__(f"Остаток товара не должен превышать {limit}")


class CategoryNotEmpty(AppError):
    code = "category_not_empty"
    message = "Нельзя удалить категорию, в которой есть товары"


class Unauthorized(AppError):
    code = "unauthorized"
    message = "Недействительные учётные данные"


class Forbidden(AppError):
    code = "forbidden"
    message = "Недостаточно прав для этой операции"


class UsernameTaken(AppError):
    code = "username_taken"
    message = "Логин уже занят"


class RateLimited(AppError):
    code = "rate_limited"
    message = "Слишком много попыток"

    def __init__(self, seconds: int):
        super().__init__()
        self.seconds = max(1, seconds)


class ExportNotReady(AppError):
    code = "export_not_ready"
    message = "Выгрузка ещё не готова"


class ExportUnavailable(AppError):
    code = "export_unavailable"
    message = "Для выгрузки нужна база данных"
