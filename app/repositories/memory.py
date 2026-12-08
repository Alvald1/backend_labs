from uuid import UUID

from app.models import Category, Product, Review


class MemoryCategoryRepository:
    def __init__(self):
        self._items: dict[UUID, Category] = {}

    async def list_all(self) -> list[Category]:
        return list(self._items.values())

    async def get(self, object_id: UUID) -> Category | None:
        return self._items.get(object_id)

    async def add(self, item: Category) -> None:
        self._items[item.id] = item

    async def save(self, item: Category) -> None:
        self._items[item.id] = item

    async def delete(self, item: Category) -> None:
        del self._items[item.id]


class MemoryReviewRepository:
    def __init__(self):
        self._items: dict[UUID, Review] = {}

    async def list_for_user(self, user_id: UUID) -> list[Review]:
        return [review for review in self._items.values() if review.user_id == user_id]

    async def get(self, object_id: UUID) -> Review | None:
        return self._items.get(object_id)

    async def add(self, item: Review) -> None:
        self._items[item.id] = item

    async def save(self, item: Review) -> None:
        self._items[item.id] = item

    async def delete(self, item: Review) -> None:
        del self._items[item.id]

    async def list_for_product(self, product_id: UUID) -> list[Review]:
        return [item for item in self._items.values() if item.product_id == product_id]


class MemoryProductRepository:
    def __init__(self, reviews: MemoryReviewRepository):
        self._items: dict[UUID, Product] = {}
        self._reviews = reviews
        self._access: dict[tuple[UUID, UUID], str] = {}

    async def list_accessible(self, user_id: UUID) -> list[tuple[Product, str]]:
        items = []
        for product in self._items.values():
            if product.seller_id == user_id:
                items.append((product, "owner"))
            elif level := self._access.get((product.id, user_id)):
                items.append((product, level))
        return items

    async def get_access(self, product_id: UUID, user_id: UUID) -> str | None:
        return self._access.get((product_id, user_id))

    async def grant_access(self, product_id: UUID, user_id: UUID, level: str) -> None:
        self._access[product_id, user_id] = level

    async def revoke_access(self, product_id: UUID, user_id: UUID) -> None:
        self._access.pop((product_id, user_id), None)

    async def get(self, object_id: UUID) -> Product | None:
        return self._items.get(object_id)

    async def add(self, item: Product) -> None:
        self._items[item.id] = item

    async def save(self, item: Product) -> None:
        self._items[item.id] = item

    async def delete(self, item: Product) -> None:
        for key in list(self._access):
            if key[0] == item.id:
                del self._access[key]
        for review in await self._reviews.list_for_product(item.id):
            await self._reviews.delete(review)
        del self._items[item.id]

    async def list_for_category(self, category_id: UUID) -> list[Product]:
        return [item for item in self._items.values() if item.category_id == category_id]
