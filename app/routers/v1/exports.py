from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.dependencies.auth import CurrentUser
from app.dependencies.database import AfterCommitDep
from app.dependencies.repositories import Session
from app.exceptions.domain import NotFound
from app.models.export import Export
from app.tasks.jobs import fail_export
from app.tasks.queue import publish

router = APIRouter(prefix="/api/v1/exports", tags=["exports"])


class ExportStatus(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: str
    created_at: datetime
    finished_at: datetime | None
    error: str | None


async def queue_export(export_id: UUID):
    if not await publish("catalog.export", export_id):
        await fail_export(export_id)


@router.post("", status_code=202)
async def start_export(
    user: CurrentUser, db: Session, after_commit: AfterCommitDep, response: Response
) -> ExportStatus:
    if db is None:
        raise HTTPException(503, "Для выгрузки нужна база данных")
    job = Export(owner_id=user.id)
    db.add(job)
    await db.flush()
    after_commit.append(lambda: queue_export(job.id))
    response.headers["Location"] = f"/api/v1/exports/{job.id}"
    return ExportStatus.model_validate(job)


async def owned_export(db, export_id, user):
    job = (
        None
        if db is None
        else await db.scalar(
            select(Export).where(Export.id == export_id, Export.owner_id == user.id)
        )
    )
    if job is None:
        raise NotFound("Выгрузка")
    return job


@router.get("/{export_id}")
async def status(
    export_id: UUID, user: CurrentUser, db: Session, response: Response
) -> ExportStatus:
    job = await owned_export(db, export_id, user)
    if job.status in ("pending", "running"):
        response.headers["Retry-After"] = "2"
    return ExportStatus.model_validate(job)


@router.get("/{export_id}/file")
async def result(export_id: UUID, user: CurrentUser, db: Session) -> list:
    job = await owned_export(db, export_id, user)
    if job.status != "ready":
        raise HTTPException(409, "Выгрузка ещё не готова")
    return job.result
