import logging

from celery import signals

from app.core.config import get_settings
from app.core.logging import checked_id, configure_logging, request_id
from app.core.monitoring import configure_sentry

log = logging.getLogger(__name__)


@signals.setup_logging.connect
def setup(**kwargs):
    configure_logging(get_settings().log_level)
    configure_sentry(get_settings())


@signals.before_task_publish.connect
def propagate(headers, **kwargs):
    if headers is not None:
        headers.setdefault("x-request-id", checked_id(request_id.get()))


@signals.task_prerun.connect
def begin(task, **kwargs):
    headers = task.request.headers or {}
    task.request.context_token = request_id.set(checked_id(headers.get("x-request-id")))
    log.info("task_started", extra={"task": task.name})


@signals.task_retry.connect
def retry(sender, **kwargs):
    log.warning("task_retry", extra={"task": sender.name})


@signals.task_postrun.connect
def finish(task, state, **kwargs):
    log.info("task_finished", extra={"task": task.name, "state": state})
    request_id.reset(task.request.context_token)
