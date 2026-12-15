import logging
from time import monotonic

import sentry_sdk
from prometheus_client import Counter, Gauge, Histogram
from sentry_sdk.scrubber import DEFAULT_DENYLIST, EventScrubber
from starlette.datastructures import Headers, MutableHeaders

from app.core.database import engine
from app.core.logging import checked_id, request_id, route_name
from app.exceptions.handlers import error_response

log = logging.getLogger(__name__)
duration = Histogram("catalog_request_seconds", "Время обработки запроса", ["route"])
requests = Counter("catalog_requests", "Завершённые запросы", ["route", "status"])
active = Gauge("catalog_requests_in_progress", "Запросы в обработке")
Gauge("catalog_db_checked_out", "Занятые соединения").set_function(engine.pool.checkedout)
Gauge("catalog_db_pool_size", "Размер пула соединений").set_function(engine.pool.size)


def before_send(event, hint):
    # Стек сохраняем без содержимого запроса, значений исключений и локальных переменных.
    for key in (
        "request",
        "user",
        "breadcrumbs",
        "extra",
        "contexts",
        "logentry",
        "message",
        "transaction",
    ):
        event.pop(key, None)
    for exc in event.get("exception", {}).get("values", []):
        exc["value"] = "[Filtered]"
        for frame in exc.get("stacktrace", {}).get("frames", []):
            for key in ("vars", "abs_path", "pre_context", "context_line", "post_context"):
                frame.pop(key, None)
    event["tags"] = {"request_id": request_id.get()}
    return event


def configure_sentry(settings):
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            environment=settings.environment,
            release=settings.release,
            default_integrations=False,
            auto_enabling_integrations=False,
            include_local_variables=False,
            send_default_pii=False,
            before_send=before_send,
            event_scrubber=EventScrubber(
                denylist=[
                    *DEFAULT_DENYLIST,
                    "email",
                    "username",
                    "password_hash",
                    "access_token",
                    "refresh_token",
                    "jwt_secret",
                ],
                recursive=True,
            ),
        )


class RequestContext:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        rid = request_id.set(checked_id(Headers(scope=scope).get("x-request-id")))
        route_token = route_name.set("unmatched")
        started = False
        status = 500
        since = monotonic()
        active.inc()

        async def send_response(message):
            nonlocal status, started
            if message["type"] == "http.response.start":
                started = True
                status = message["status"]
                route_name.set(getattr(scope.get("route"), "path", "unmatched"))
                MutableHeaders(scope=message)["X-Request-ID"] = request_id.get()
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        except Exception as exc:
            log.exception("unhandled_exception")
            sentry_sdk.capture_exception(exc)
            if started:
                raise
            response = error_response(500, "internal_error", "Внутренняя ошибка сервиса")
            await response(scope, receive, send_response)
        finally:
            route = route_name.get()
            duration.labels(route).observe(monotonic() - since)
            requests.labels(route, str(status)).inc()
            active.dec()
            route_name.reset(route_token)
            request_id.reset(rid)
