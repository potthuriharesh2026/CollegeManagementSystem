from __future__ import annotations

import json
import logging
import uuid
from unittest.mock import MagicMock

import pytest
from django_bolt.error_handlers import BoltError

from apps.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationDomainError,
    api_error_formatter,
)
from apps.core.logging import (
    JsonFormatter,
    RequestIdFilter,
    redact_secrets,
    reset_request_id,
    set_request_id,
)
from apps.core.models import OutboxEvent
from apps.core.outbox import (
    clear_outbox_handlers,
    dispatch_outbox_event,
    enqueue_outbox_event,
    register_outbox_handler,
    relay_pending_outbox_events,
)
from apps.core.pagination import build_page_meta
from apps.core.rls import (
    drop_rls_policy_sql,
    get_current_institution_id,
    rls_policy_sql,
    tenant_context,
)
from apps.core.storage import (
    S3StorageBackend,
    StubCleanScanner,
    compute_sha256,
    sanitize_filename,
    validate_upload,
)


def test_secret_redaction_and_json_logging() -> None:
    payload = {
        "user": "alice@example.edu",
        "password": "super-secret-password",
        "nested": {"api_key": "cmk_live_123", "ok": True},
        "items": [{"otp": "123456"}],
    }
    redacted = redact_secrets(payload)
    assert redacted["user"] == "alice@example.edu"
    assert redacted["password"] == "[REDACTED]"
    assert redacted["nested"]["api_key"] == "[REDACTED]"
    assert redacted["nested"]["ok"] is True
    assert redacted["items"][0]["otp"] == "[REDACTED]"

    token = set_request_id("trace-abc")
    try:
        record = logging.LogRecord("apps.test", logging.INFO, __file__, 1, "hello", (), None)
        record.extra_data = {"token": "jwt-xyz", "action": "login"}
        assert RequestIdFilter().filter(record) is True
        formatted = json.loads(JsonFormatter().format(record))
        assert formatted["request_id"] == "trace-abc"
        assert formatted["data"]["token"] == "[REDACTED]"
        assert formatted["data"]["action"] == "login"
    finally:
        reset_request_id(token)


def test_error_formatter_domain_errors() -> None:
    fake_req = MagicMock()
    fake_req.path = "/api/v1/test"
    fake_req.state = {"request_id": "req-domain-1"}
    fake_req.headers = {}

    for exc_cls, expected_status in [
        (NotFoundError, 404),
        (ConflictError, 409),
        (ForbiddenError, 403),
        (UnauthorizedError, 401),
        (ValidationDomainError, 422),
    ]:
        exc = exc_cls("custom detail")
        bolt_err = BoltError(status=expected_status, kind="domain", detail="ignored", exception=exc)
        resp = api_error_formatter(bolt_err, fake_req)
        assert resp.status_code == expected_status
        assert resp.content["request_id"] == "req-domain-1"
        assert resp.content["detail"] == "custom detail"


@pytest.mark.django_db
def test_pagination_and_rls_helpers() -> None:
    meta = build_page_meta(page=0, page_size=500, total=205)
    assert meta.page == 1
    assert meta.page_size == 100
    assert meta.total_pages == 3

    inst_a = uuid.uuid4()
    inst_b = uuid.uuid4()
    assert get_current_institution_id() is None
    with tenant_context(inst_a):
        assert get_current_institution_id() == inst_a
        with tenant_context(inst_b):
            assert get_current_institution_id() == inst_b
        assert get_current_institution_id() == inst_a
    assert get_current_institution_id() is None

    sql = rls_policy_sql("system_campus")
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert "FORCE ROW LEVEL SECURITY" in sql
    assert "DROP POLICY IF EXISTS" in drop_rls_policy_sql("system_campus")


def test_storage_validation_and_malware_stub() -> None:
    assert sanitize_filename("../../etc/passwd?bad.pdf") == "passwd_bad.pdf"
    name, mime = validate_upload(
        filename="../report.pdf", content_type="application/pdf; charset=utf-8", size_bytes=1024
    )
    assert name == "report.pdf"
    assert mime == "application/pdf"

    with pytest.raises(ValidationDomainError):
        validate_upload(filename="shell.exe", content_type="application/pdf", size_bytes=100)
    with pytest.raises(ValidationDomainError):
        validate_upload(filename="doc.pdf", content_type="application/x-msdownload", size_bytes=100)
    with pytest.raises(ValidationDomainError):
        validate_upload(filename="doc.pdf", content_type="application/pdf", size_bytes=0)

    scanner = StubCleanScanner()
    assert scanner.scan_bytes(b"hello world").clean is True
    assert scanner.scan_bytes(StubCleanScanner.EICAR_SIGNATURE).clean is False
    assert len(compute_sha256(b"abc")) == 64

    key = S3StorageBackend.build_object_key(
        institution_id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
        document_id=uuid.UUID("22222222-2222-2222-2222-222222222222"),
        safe_filename="doc.pdf",
    )
    assert key.startswith("tenants/11111111-1111-1111-1111-111111111111/documents/")


@pytest.mark.django_db
def test_outbox_enqueue_and_relay_success_and_retry() -> None:
    clear_outbox_handlers()
    received: list[uuid.UUID] = []

    def ok_handler(event: OutboxEvent) -> None:
        received.append(event.aggregate_id)

    inst_id = uuid.uuid4()
    agg_id = uuid.uuid4()
    register_outbox_handler("system.test.created", ok_handler)
    event = enqueue_outbox_event(
        institution_id=inst_id,
        event_type="system.test.created",
        aggregate_type="TestAggregate",
        aggregate_id=agg_id,
        payload={"hello": "world"},
    )
    count = relay_pending_outbox_events(institution_id=inst_id)
    event.refresh_from_db()
    assert count == 1
    assert received == [agg_id]
    assert event.status == OutboxEvent.Status.PUBLISHED

    clear_outbox_handlers()

    def failing_handler(_event: OutboxEvent) -> None:
        raise RuntimeError("downstream unavailable")

    register_outbox_handler("system.test.failed", failing_handler)
    bad_event = enqueue_outbox_event(
        institution_id=inst_id,
        event_type="system.test.failed",
        aggregate_type="TestAggregate",
        aggregate_id=uuid.uuid4(),
        payload={},
    )
    for _ in range(5):
        assert dispatch_outbox_event(bad_event) is False
    bad_event.refresh_from_db()
    assert bad_event.attempts == 5
    assert bad_event.status == OutboxEvent.Status.FAILED
    clear_outbox_handlers()


@pytest.mark.django_db
def test_idempotency_execute_replay_and_conflict() -> None:
    from apps.core.idempotency import execute_idempotent

    inst_id = uuid.uuid4()
    calls = 0

    def create_op() -> dict[str, str]:
        nonlocal calls
        calls += 1
        return {"receipt": f"R-{calls}"}

    status1, body1, replayed1 = execute_idempotent(
        institution_id=inst_id,
        scope_key="finance.payment",
        idempotency_key="idem-1",
        payload={"amount": 1000},
        status_code=201,
        fn=create_op,
    )
    status2, body2, replayed2 = execute_idempotent(
        institution_id=inst_id,
        scope_key="finance.payment",
        idempotency_key="idem-1",
        payload={"amount": 1000},
        status_code=201,
        fn=create_op,
    )
    assert (status1, body1, replayed1) == (201, {"receipt": "R-1"}, False)
    assert (status2, body2, replayed2) == (201, {"receipt": "R-1"}, True)
    assert calls == 1

    with pytest.raises(ConflictError):
        execute_idempotent(
            institution_id=inst_id,
            scope_key="finance.payment",
            idempotency_key="idem-1",
            payload={"amount": 2000},
            status_code=201,
            fn=create_op,
        )
