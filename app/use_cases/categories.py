from uuid import UUID, uuid4

from app.core.permissions import has_permission
from app.exceptions.domain import CategoryNotEmpty, Forbidden, NotFound
from app.models import Category
from app.models.user import User
from app.repositories.categories import CategoryRepository
from app.repositories.products import ProductRepository
from app.schemas.category import CategoryCreate, CategoryPatch, CategoryRead, CategoryReplace
from app.services.redis import CategoryCache


class CategoryService:
    def __init__(
        self,
        categories: CategoryRepository,
        products: ProductRepository,
        cache: CategoryCache | None,
        callbacks: list,
    ):
        self.cache = cache
        self.callbacks = callbacks
        self._categories = categories
        self._products = products

    async def list_all(self) -> list[CategoryRead]:
        if self.cache and (cached := await self.cache.get()) is not None:
            return cached
        items = [CategoryRead.model_validate(row) for row in await self._categories.list_all()]
        if self.cache:
            await self.cache.set(items)
        return items

    def changed(self):
        if self.cache:
            self.callbacks.append(self.cache.invalidate)

    async def get(self, category_id: UUID) -> Category:
        category = await self._categories.get(category_id)
        if category is None:
            raise NotFound("Категория")
        return category

    @staticmethod
    def _check_write(user: User) -> None:
        if not has_permission(user, "manage_categories"):
            raise Forbidden()

    async def create(self, payload: CategoryCreate, user: User) -> Category:
        category = Category(id=uuid4(), **payload.model_dump())
        await self._categories.add(category)
        self.changed()
        return category

    async def replace(self, category_id: UUID, payload: CategoryReplace, user: User) -> Category:
        self._check_write(user)
        category = await self.get(category_id)
        category.name = payload.name
        category.description = payload.description
        await self._categories.save(category)
        self.changed()
        return category

    async def patch(self, category_id: UUID, payload: CategoryPatch, user: User) -> Category:
        self._check_write(user)
        category = await self.get(category_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(category, field, value)
        await self._categories.save(category)
        self.changed()
        return category

    async def delete(self, category_id: UUID, user: User) -> None:
        self._check_write(user)
        category = await self.get(category_id)
        if await self._products.list_for_category(category_id):
            raise CategoryNotEmpty(category_id)
        await self._categories.delete(category)
        self.changed()
