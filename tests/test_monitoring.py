import json
import logging

from prometheus_client import generate_latest

from app.core.logging import JsonFormatter
from app.core.monitoring import requests


async def test_metric_route_labels(client):
    await client.get("/api/v1/categories/030ec821-271b-407f-a54e-c9432429b1d1")
    await client.get("/unknown-address-for-test")
    samples = generate_latest(requests).decode()
    assert 'route="/api/v1/categories/{category_id}"' in samples
    assert 'route="unmatched"' in samples
    assert "030ec821" not in samples
    assert "unknown-address-for-test" not in samples


def test_access_log_discards_request_data():
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        "%s",
        ("192.0.2.1:7777", "GET", "/health?email=student@example.org", "1.1", 200),
        None,
    )
    output = JsonFormatter().format(record)
    assert json.loads(output)["status"] == 200
    assert "192.0.2.1" not in output
    assert "student@example.org" not in output
