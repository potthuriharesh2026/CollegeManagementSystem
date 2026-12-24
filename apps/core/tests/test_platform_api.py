from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from django_bolt.testing import TestClient

from config.api import api


@pytest.mark.django_db(transaction=True)
def test_health_endpoint_and_security_headers() -> None:
    with TestClient(api) as client:
        resp = client.get("/health")

    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
    assert resp.headers.get("x-request-id")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "no-referrer"
    assert resp.headers.get("cache-control") == "no-store"


@pytest.mark.django_db(transaction=True)
def test_ready_endpoint_healthy_and_degraded() -> None:
    with (
        patch("config.api.redis.Redis.from_url") as mock_from_url,
        TestClient(api) as client,
    ):
        mock_client = MagicMock()
        mock_client.ping.return_value = True
        mock_from_url.return_value = mock_client

        ok_resp = client.get("/ready")
        assert ok_resp.status_code == 200
        assert ok_resp.json()["status"] == "healthy"

        mock_client.ping.side_effect = ConnectionError("redis down")
        bad_resp = client.get("/ready")
        assert bad_resp.status_code == 503
        assert bad_resp.json()["status"] == "unhealthy"


@pytest.mark.django_db(transaction=True)
def test_openapi_schema_and_v1_meta() -> None:
    with TestClient(api) as client:
        meta_resp = client.get("/api/v1/meta", headers={"X-Request-ID": "req-phase0-123"})
        docs_resp = client.get("/docs/openapi.json")

    assert meta_resp.status_code == 200
    assert meta_resp.json() == {"service": "cmbackend", "version": "1.0.0", "status": "ok"}
    assert meta_resp.headers.get("x-request-id") == "req-phase0-123"

    assert docs_resp.status_code == 200
    schema = docs_resp.json()
    assert "/api/v1/meta" in schema["paths"]


@pytest.mark.django_db(transaction=True)
def test_rfc9457_error_format_on_not_found() -> None:
    with TestClient(api) as client:
        resp = client.get("/api/v1/does-not-exist", headers={"X-Request-ID": "err-req-1"})

    assert resp.status_code == 404
    assert "application/problem+json" in resp.headers.get("content-type", "")
    body = resp.json()
    assert body["status"] == 404
    assert body["title"] == "Not Found"
    assert body["instance"] == "/api/v1/does-not-exist"
    assert body["request_id"] == "err-req-1"
    assert body["type"].startswith("urn:cmbackend:error:")
