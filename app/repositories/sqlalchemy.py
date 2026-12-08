from uuid import UUID

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product, ProductEvent, Review
from app.models.product import ProductAccess


class SqlAlchemyCategoryRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def list_all(self) -> list[Category]:
        result = await self._session.scalars(
            select(Category).order_by(Category.created_at, Category.id)
        )
        return list(result)

    async def get(self, object_id: UUID) -> Category | None:
        return await self._session.get(Category, object_id)

    async def add(self, item: Category) -> None:
        self._session.add(item)
        await self._session.flush()

    async def save(self, item: Category) -> None:
        await self._session.flush()

    async def delete(self, item: Category) -> None:
        await self._session.delete(item)
        await self._session.flush()


class SqlAlchemyProductRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def list_accessible(self, user_id: UUID) -> list[tuple[Product, str]]:
        result = await self._session.execute(
            select(Product, ProductAccess.level)
            .outerjoin(
                ProductAccess,
                and_(ProductAccess.product_id == Product.id, ProductAccess.user_id == user_id),
            )
            .where(or_(Product.seller_id == user_id, ProductAccess.level.is_not(None)))
            .order_by(Product.created_at, Product.id)
        )
        return [
            (product, "owner" if product.seller_id == user_id else level)
            for product, level in result
        ]

    async def get_access(self, product_id: UUID, user_id: UUID) -> str | None:
        grant = await self._session.get(ProductAccess, (product_id, user_id))
        return grant.level if grant else None

    async def grant_access(self, product_id: UUID, user_id: UUID, level: str) -> None:
        statement = insert(ProductAccess).values(
            product_id=product_id, user_id=user_id, level=level
        )
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[ProductAccess.product_id, ProductAccess.user_id],
                set_={"level": level},
            )
        )

    async def revoke_access(self, product_id: UUID, user_id: UUID) -> None:
        await self._session.execute(
            delete(ProductAccess).where(
                ProductAccess.product_id == product_id, ProductAccess.user_id == user_id
            )
        )

    async def get(self, object_id: UUID) -> Product | None:
        return await self._session.get(Product, object_id)

    async def add(self, item: Product) -> None:
        self._session.add(item)
        await self._session.flush()
        await self._record(item.id, "create")

    async def save(self, item: Product) -> None:
        await self._session.flush()
        await self._record(item.id, "replace")

    async def delete(self, item: Product) -> None:
        await self._session.delete(item)
        await self._session.flush()
        await self._record(item.id, "delete")

    async def _record(self, product_id: UUID, action: str) -> None:
        self._session.add(ProductEvent(product_id=product_id, action=action))
        await self._session.flush()

    async def list_for_category(self, category_id: UUID) -> list[Product]:
        result = await self._session.scalars(
            select(Product).where(Product.category_id == category_id)
        )
        return list(result)


class SqlAlchemyReviewRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def list_for_user(self, user_id: UUID) -> list[Review]:
        result = await self._session.scalars(
            select(Review).where(Review.user_id == user_id).order_by(Review.created_at, Review.id)
        )
        return list(result)

    async def get(self, object_id: UUID) -> Review | None:
        return await self._session.get(Review, object_id)

    async def add(self, item: Review) -> None:
        self._session.add(item)
        await self._session.flush()

    async def save(self, item: Review) -> None:
        await self._session.flush()

    async def delete(self, item: Review) -> None:
        await self._session.delete(item)
        await self._session.flush()
