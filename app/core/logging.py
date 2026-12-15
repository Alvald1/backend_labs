import json
import logging
import re
import sys
import traceback
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

request_id = ContextVar("request_id", default="-")
route_name = ContextVar("route_name", default="unmatched")
valid_id = re.compile(r"[A-Za-z0-9-]{8,64}")


def checked_id(value):
    return value if isinstance(value, str) and valid_id.fullmatch(value) else uuid4().hex


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "module": record.name,
            "request_id": request_id.get(),
        }
        if (
            record.name == "uvicorn.access"
            and isinstance(record.args, tuple)
            and len(record.args) == 5
        ):
            _, method, _, _, status = record.args
            entry.update(
                message="http_request", method=method, route=route_name.get(), status=status
            )
        elif record.name.startswith("app."):
            entry["message"] = record.getMessage()
            for field in ("object_id", "task", "state"):
                if field in record.__dict__:
                    entry[field] = record.__dict__[field]
        else:
            # Сторонние библиотеки могут записать URL, SQL-параметры, аргументы задач и SMTP-ответ.
            entry["message"] = f"{record.module}.{record.funcName}"
        if record.exc_info and record.exc_info[0]:
            entry["exception"] = record.exc_info[0].__name__
            entry["traceback"] = [
                f"{Path(frame.filename).name}:{frame.lineno} {frame.name}"
                for frame in traceback.extract_tb(record.exc_info[2])
            ]
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level):
    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [stream]
    root.setLevel(level)
    for name in (
        "uvicorn",
        "uvicorn.error",
        "uvicorn.access",
        "celery",
        "celery.task",
        "celery.app.trace",
        "sqlalchemy.engine.Engine",
    ):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = True
        logger.setLevel(logging.NOTSET)
