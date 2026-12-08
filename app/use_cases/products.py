from typing import Literal
from uuid import UUID, uuid4

from app.core.permissions import has_permission
from app.exceptions.domain import DuplicateProduct, NotFound, StockLimitExceeded
from app.models import Product
from app.models.user import User
from app.repositories.categories import CategoryRepository
from app.repositories.products import ProductRepository
from app.repositories.users import UserRepository
from app.schemas.product import ProductCondition, ProductCreate, ProductReplace, ProductSort


class ProductService:
    def __init__(
        self,
        products: ProductRepository,
        categories: CategoryRepository,
        users: UserRepository,
        max_stock: int,
    ):
        self._products = products
        self._categories = categories
        self._users = users
        self._max_stock = max_stock

    async def list_all(
        self,
        user: User,
        limit: int,
        offset: int,
        condition: ProductCondition | None,
        min_price: float | None,
        max_price: float | None,
        sort_by: ProductSort,
    ) -> list[tuple[Product, str]]:
        products = await self._products.list_accessible(user.id)
        if condition is not None:
            products = [item for item in products if item[0].condition == condition]
        if min_price is not None:
            products = [item for item in products if item[0].price >= min_price]
        if max_price is not None:
            products = [item for item in products if item[0].price <= max_price]
        products.sort(key=lambda item: getattr(item[0], sort_by.value))
        return products[offset : offset + limit]

    async def get(
        self, product_id: UUID, user: User, required: Literal["read", "edit", "manage"] = "read"
    ) -> Product:
        product = await self._products.get(product_id)
        if product is None:
            raise NotFound("Товар")
        if product.seller_id == user.id or has_permission(user, "access_others"):
            return product
        if required != "manage":
            level = await self._products.get_access(product_id, user.id)
            if level == "edit" or (level == "read" and required == "read"):
                return product
        raise NotFound("Товар")

    async def grant_access(
        self, product_id: UUID, recipient_id: UUID, level: str, user: User
    ) -> None:
        await self.get(product_id, user, "manage")
        if await self._users.get(recipient_id) is None:
            raise NotFound("Пользователь")
        await self._products.grant_access(product_id, recipient_id, level)

    async def revoke_access(self, product_id: UUID, recipient_id: UUID, user: User) -> None:
        await self.get(product_id, user, "manage")
        await self._products.revoke_access(product_id, recipient_id)

    async def _check_rules(
        self, payload: ProductCreate, seller_id: UUID, except_id: UUID | None = None
    ):
        if await self._categories.get(payload.category_id) is None:
            raise NotFound("Категория")
        if payload.stock > self._max_stock:
            raise StockLimitExceeded(self._max_stock)
        for other in await self._products.list_for_category(payload.category_id):
            if (
                other.id != except_id
                and other.seller_id == seller_id
                and other.name == payload.name
            ):
                raise DuplicateProduct()

    async def create(self, payload: ProductCreate, user: User) -> Product:
        await self._check_rules(payload, user.id)
        product = Product(
            id=uuid4(),
            seller_id=user.id,
            effective_price=payload.effective_price,
            **payload.model_dump(),
        )
        await self._products.add(product)
        return product

    async def replace(self, product_id: UUID, payload: ProductReplace, user: User) -> Product:
        product = await self.get(product_id, user, "edit")
        await self._check_rules(payload, product.seller_id, except_id=product_id)
        for field, value in payload.model_dump().items():
            setattr(product, field, value)
        product.effective_price = payload.effective_price
        await self._products.save(product)
        return product

    async def delete(self, product_id: UUID, user: User) -> None:
        product = await self.get(product_id, user, "manage")
        await self._products.delete(product)
