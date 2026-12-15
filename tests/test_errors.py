import json
from uuid import UUID

import pytest

from app.core.monitoring import before_send
from app.dependencies.services import get_category_service
from app.main import app
from tests import BASE


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [("GET", "/unknown", 404, "route_not_found"), ("POST", "/health", 405, "method_not_allowed")],
)
async def test_framework_errors(client, method, path, status, code):
    res = await client.request(method, path, headers={"X-Request-ID": "demo-001"})
    error = res.json()["error"]
    assert res.status_code == status
    assert error["code"] == code
    assert error["message"]
    assert res.headers["X-Request-ID"] == error["request_id"] == "demo-001"
    if status == 405:
        assert "GET" in res.headers["Allow"]


async def test_validation_without_values(client):
    res = await client.post(
        BASE + "/auth/register",
        json={"username": "user", "password": "x7Pwd!", "private-unexpected-key": "sensitive"},
    )
    assert res.status_code == 422
    error = res.json()["error"]
    assert error["details"][0]["field"] == "body.password"
    assert error["request_id"] == res.headers["X-Request-ID"]
    assert all(value not in res.text for value in ("x7Pwd!", "private-unexpected-key", "sensitive"))


async def test_generic_500(client):
    def broken():
        raise RuntimeError("private query text")

    app.dependency_overrides[get_category_service] = broken
    res = await client.get(BASE + "/categories", headers={"X-Request-ID": "invalid id!"})
    error = res.json()["error"]
    assert res.status_code == 500
    assert (error["code"], error["message"]) == ("internal_error", "Внутренняя ошибка сервиса")
    assert UUID(error["request_id"]).version == 4
    assert res.headers["X-Request-ID"] == error["request_id"]
    assert "private" not in res.text


def test_sentry_event_excludes_personal_data():
    raw = {
        "request": {"data": {"email": "private@example.org"}},
        "exception": {
            "values": [
                {
                    "type": "ValueError",
                    "value": "for private@example.org",
                    "stacktrace": {"frames": [{"vars": {"password": "secret-value"}}]},
                }
            ]
        },
    }
    event = before_send(raw, {})
    assert event["exception"]["values"][0]["type"] == "ValueError"
    assert "private@example.org" not in json.dumps(event)
    assert "secret-value" not in json.dumps(event)
