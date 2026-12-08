from uuid import UUID, uuid4

from app.core.permissions import has_permission
from app.exceptions.domain import NotFound
from app.models import Review
from app.models.user import User
from app.repositories.reviews import ReviewRepository
from app.schemas.review import ReviewCreate, ReviewPatch, ReviewReplace
from app.use_cases.products import ProductService


class ReviewService:
    def __init__(self, reviews: ReviewRepository, products: ProductService):
        self._reviews = reviews
        self._products = products

    async def list_all(self, user: User) -> list[Review]:
        return await self._reviews.list_for_user(user.id)

    async def get(self, review_id: UUID, user: User) -> Review:
        review = await self._reviews.get(review_id)
        if review is None or (
            review.user_id != user.id and not has_permission(user, "access_others")
        ):
            raise NotFound("Отзыв")
        return review

    async def create(self, payload: ReviewCreate, user: User) -> Review:
        await self._products.get(payload.product_id, user, "edit")
        review = Review(id=uuid4(), user_id=user.id, **payload.model_dump())
        await self._reviews.add(review)
        return review

    async def replace(self, review_id: UUID, payload: ReviewReplace, user: User) -> Review:
        review = await self.get(review_id, user)
        await self._products.get(payload.product_id, user, "edit")
        for field, value in payload.model_dump().items():
            setattr(review, field, value)
        await self._reviews.save(review)
        return review

    async def patch(self, review_id: UUID, payload: ReviewPatch, user: User) -> Review:
        review = await self.get(review_id, user)
        if payload.product_id is not None:
            await self._products.get(payload.product_id, user, "edit")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(review, field, value)
        await self._reviews.save(review)
        return review

    async def delete(self, review_id: UUID, user: User) -> None:
        review = await self.get(review_id, user)
        await self._reviews.delete(review)
