import asyncio
import logging
from uuid import UUID

from celery import Celery
from kombu.exceptions import OperationalError

from app.core.config import get_settings
from app.tasks import logging as task_logging  # noqa: F401

config = get_settings().broker
celery_app = Celery("catalog", broker=config.url, include=["app.tasks.jobs"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=60,
    broker_connection_timeout=2,
    task_publish_retry=False,
    timezone="UTC",
    beat_schedule={
        "cleanup-exports": {
            "task": "catalog.cleanup",
            "schedule": config.cleanup_interval,
            "options": {"expires": config.cleanup_interval},
        },
    },
)


async def publish(task: str, object_id: UUID) -> bool:
    try:
        await asyncio.to_thread(celery_app.send_task, task, args=[str(object_id)], retry=False)
    except (OperationalError, OSError):
        logging.getLogger(__name__).error("broker_unavailable", extra={"object_id": str(object_id)})
        return False
    return True
