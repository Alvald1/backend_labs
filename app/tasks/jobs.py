import asyncio
import logging
import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from uuid import UUID

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.models import Product, User
from app.models.export import Export
from app.schemas.product import ProductRead
from app.tasks.queue import celery_app

log = logging.getLogger(__name__)
settings = get_settings()
sessions = async_sessionmaker(
    create_async_engine(settings.database_url, poolclass=NullPool, hide_parameters=True)
)


@celery_app.task(
    name="catalog.welcome",
    autoretry_for=(OSError, smtplib.SMTPException),
    retry_backoff=True,
    retry_jitter=False,
    max_retries=5,
)
def welcome(user_id: str):
    return asyncio.run(send_welcome(UUID(user_id)))


async def send_welcome(user_id: UUID):
    async with sessions.begin() as db:
        email = await db.scalar(
            update(User)
            .where(User.id == user_id, User.email.is_not(None), User.confirmation_sent_at.is_(None))
            .values(confirmation_sent_at=func.now())
            .returning(User.email)
        )
        if email is None:
            log.info("welcome_already_sent_or_missing", extra={"object_id": str(user_id)})
            return "skipped"
        try:
            address = TypeAdapter(EmailStr).validate_python(email)
        except ValidationError:
            await db.rollback()
            return "invalid_address"
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = (
            settings.mail.sender,
            address,
            "Регистрация в каталоге",
        )
        msg.set_content("Учётная запись каталога товаров создана.")
        with smtplib.SMTP(
            settings.mail.host, settings.mail.port, timeout=settings.mail.timeout
        ) as smtp:
            smtp.send_message(msg)
    return "sent"


@celery_app.task(name="catalog.export")
def export_catalog(export_id: str):
    asyncio.run(build_export(UUID(export_id)))


async def build_export(export_id: UUID):
    try:
        async with sessions.begin() as db:
            owner = await db.scalar(
                update(Export)
                .where(Export.id == export_id, Export.status.in_(["pending", "running"]))
                .values(status="running")
                .returning(Export.owner_id)
            )
        if owner is None:
            return
        async with sessions.begin() as db:
            rows = await db.scalars(
                select(Product).where(Product.seller_id == owner).order_by(Product.id)
            )
            data = [ProductRead.model_validate(row).model_dump(mode="json") for row in rows]
            await db.execute(
                update(Export)
                .where(Export.id == export_id, Export.status == "running")
                .values(status="ready", result=data, finished_at=func.now())
            )
    except Exception:
        log.exception("export_failed", extra={"object_id": str(export_id)})
        await fail_export(export_id)


async def fail_export(export_id: UUID):
    async with sessions.begin() as db:
        await db.execute(
            update(Export)
            .where(Export.id == export_id, Export.status.in_(["pending", "running"]))
            .values(
                status="failed", error="Не удалось подготовить выгрузку", finished_at=func.now()
            )
        )


@celery_app.task(name="catalog.cleanup")
def cleanup_exports():
    return asyncio.run(cleanup())


async def cleanup():
    cutoff = datetime.now(UTC) - timedelta(hours=settings.broker.retention_hours)
    async with sessions.begin() as db:
        deleted = await db.execute(delete(Export).where(Export.finished_at < cutoff))
        return deleted.rowcount
