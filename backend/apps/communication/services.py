from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db import IntegrityError
from django.utils import timezone

from apps.communication.adapters import get_channel_adapter
from apps.communication.models import (
    Channel,
    Circular,
    CommunicationTemplate,
    NotificationDeliveryAttempt,
    NotificationMessage,
    NotificationPreference,
)
from apps.communication.schemas import (
    CircularBroadcastOut,
    CircularCreateIn,
    CircularOut,
    CircularPageOut,
    CircularUpdateIn,
    DeliveryAttemptOut,
    NotificationDetailOut,
    NotificationOut,
    PreferenceOut,
    PreferenceSetIn,
    SendNotificationIn,
    TemplateCreateIn,
    TemplateOut,
)
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.models import OutboxEvent
from apps.core.outbox import enqueue_outbox_event, register_outbox_handler
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution
from apps.system.models import DpdpConsent


def _to_template_out(t: CommunicationTemplate) -> TemplateOut:
    return TemplateOut(
        id=t.id,
        institution_id=t.institution_id,
        code=t.code,
        name=t.name,
        channel=t.channel,
        subject_template=t.subject_template,
        body_template=t.body_template,
        variables_schema=list(t.variables_schema or []),
        is_active=t.is_active,
        created_at=t.created_at,
    )


def _to_circular_out(c: Circular) -> CircularOut:
    return CircularOut(
        id=c.id,
        institution_id=c.institution_id,
        title=c.title,
        body=c.body,
        category=c.category,
        target_audience=c.target_audience,
        target_campus_id=c.target_campus_id,
        target_department_id=c.target_department_id,
        attachment_document_id=c.attachment_document_id,
        status=c.status,
        published_at=c.published_at,
        expires_at=c.expires_at,
        created_at=c.created_at,
    )


def _to_notification_out(msg: NotificationMessage) -> NotificationOut:
    return NotificationOut(
        id=msg.id,
        institution_id=msg.institution_id,
        channel=msg.channel,
        category=msg.category,
        recipient_user_id=msg.recipient_user_id,
        recipient_address=msg.recipient_address,
        subject=msg.subject,
        body=msg.body,
        status=msg.status,
        attempts=msg.attempts,
        provider_message_id=msg.provider_message_id,
        last_error=msg.last_error,
        sent_at=msg.sent_at,
        created_at=msg.created_at,
    )


def _render_template(template_str: str, variables: dict[str, Any]) -> str:
    rendered = template_str
    for key, value in variables.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", str(value))
    return rendered


def create_template(
    actor: AuthActor, payload: TemplateCreateIn, *, institution_id: UUID | None = None
) -> TemplateOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.channel not in Channel.values:
        raise ValidationDomainError(f"Invalid channel: {payload.channel}")
    try:
        with tenant_atomic(inst_id):
            tmpl = CommunicationTemplate.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                channel=payload.channel,
                subject_template=payload.subject_template,
                body_template=payload.body_template,
                variables_schema=payload.variables_schema,
            )
            record_audit(
                institution_id=inst_id,
                action="comm.template_created",
                resource_type="CommunicationTemplate",
                resource_id=tmpl.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
            )
            return _to_template_out(tmpl)
    except IntegrityError as exc:
        raise ConflictError("Template with this code and channel already exists") from exc


def list_templates(actor: AuthActor, *, institution_id: UUID | None = None) -> list[TemplateOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [
            _to_template_out(t)
            for t in CommunicationTemplate.objects.filter(institution_id=inst_id)
        ]


def create_circular(
    actor: AuthActor, payload: CircularCreateIn, *, institution_id: UUID | None = None
) -> CircularOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.category not in Circular.Category.values:
        raise ValidationDomainError(f"Invalid category: {payload.category}")
    if payload.target_audience not in Circular.Audience.values:
        raise ValidationDomainError(f"Invalid target_audience: {payload.target_audience}")
    with tenant_atomic(inst_id):
        circ = Circular.objects.create(
            institution_id=inst_id,
            title=payload.title.strip(),
            body=payload.body,
            category=payload.category,
            target_audience=payload.target_audience,
            target_campus_id=payload.target_campus_id,
            target_department_id=payload.target_department_id,
            attachment_document_id=payload.attachment_document_id,
            expires_at=payload.expires_at,
        )
        record_audit(
            institution_id=inst_id,
            action="comm.circular_created",
            resource_type="Circular",
            resource_id=circ.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_circular_out(circ)


def publish_circular(
    actor: AuthActor, circular_id: UUID, *, institution_id: UUID | None = None
) -> CircularOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        circ = Circular.objects.filter(institution_id=inst_id, id=circular_id).first()
        if circ is None:
            raise NotFoundError("Circular not found")
        circ.status = Circular.Status.PUBLISHED
        circ.published_at = timezone.now()
        circ.published_by_id = actor.user_id
        circ.save(update_fields=["status", "published_at", "published_by_id", "updated_at"])
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="comm.circular.published",
            aggregate_type="Circular",
            aggregate_id=circ.id,
            payload={"title": circ.title, "audience": circ.target_audience},
        )
        record_audit(
            institution_id=inst_id,
            action="comm.circular_published",
            resource_type="Circular",
            resource_id=circ.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_circular_out(circ)


def update_circular(
    actor: AuthActor,
    circular_id: UUID,
    payload: CircularUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> CircularOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.category is not None and payload.category not in Circular.Category.values:
        raise ValidationDomainError(f"Invalid category: {payload.category}")
    if (
        payload.target_audience is not None
        and payload.target_audience not in Circular.Audience.values
    ):
        raise ValidationDomainError(f"Invalid target_audience: {payload.target_audience}")
    if payload.status is not None and payload.status not in Circular.Status.values:
        raise ValidationDomainError(f"Invalid circular status: {payload.status}")
    with tenant_atomic(inst_id):
        circ = Circular.objects.filter(institution_id=inst_id, id=circular_id).first()
        if circ is None:
            raise NotFoundError("Circular not found")
        if payload.title is not None:
            circ.title = payload.title.strip()
        if payload.body is not None:
            circ.body = payload.body
        if payload.category is not None:
            circ.category = payload.category
        if payload.target_audience is not None:
            circ.target_audience = payload.target_audience
        if payload.status is not None:
            circ.status = payload.status
        circ.save(
            update_fields=[
                "title",
                "body",
                "category",
                "target_audience",
                "status",
                "updated_at",
            ]
        )
        return _to_circular_out(circ)


def archive_circular(
    actor: AuthActor, circular_id: UUID, *, institution_id: UUID | None = None
) -> CircularOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        circ = Circular.objects.filter(institution_id=inst_id, id=circular_id).first()
        if circ is None:
            raise NotFoundError("Circular not found")
        circ.status = Circular.Status.ARCHIVED
        circ.save(update_fields=["status", "updated_at"])
        return _to_circular_out(circ)


def broadcast_circular(
    actor: AuthActor, circular_id: UUID, *, institution_id: UUID | None = None
) -> CircularBroadcastOut:
    from apps.system.models import User

    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        circ = Circular.objects.filter(institution_id=inst_id, id=circular_id).first()
        if circ is None:
            raise NotFoundError("Circular not found")
        users = list(User.objects.filter(institution_id=inst_id, is_active=True))
        dispatched = 0
        now = timezone.now()
        for u in users:
            if not _has_delivery_consent(
                institution_id=inst_id,
                recipient_user_id=u.id,
                recipient_address=u.email,
                channel="IN_APP",
                category=circ.category,
            ):
                continue
            NotificationMessage.objects.create(
                institution_id=inst_id,
                channel="IN_APP",
                category=circ.category,
                recipient_user_id=u.id,
                recipient_address=u.email,
                circular=circ,
                subject=circ.title,
                body=circ.body,
                status=NotificationMessage.Status.SENT,
                attempts=1,
                sent_at=now,
            )
            dispatched += 1
        return CircularBroadcastOut(circular_id=circ.id, dispatched_count=dispatched)


def list_circulars(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> CircularPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = Circular.objects.filter(institution_id=inst_id)
        if status:
            qs = qs.filter(status=status)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [_to_circular_out(c) for c in qs[offset : offset + safe_size]]
    return CircularPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


def set_notification_preference(
    actor: AuthActor, payload: PreferenceSetIn, *, institution_id: UUID | None = None
) -> PreferenceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.channel not in Channel.values:
        raise ValidationDomainError(f"Invalid channel: {payload.channel}")
    target_user_id = payload.user_id or actor.user_id
    if target_user_id is None:
        raise ValidationDomainError("user_id is required")
    assert_self_or_manage(
        actor, target_user_id, "comm.circular.manage", label="notification preference"
    )
    with tenant_atomic(inst_id):
        pref, _ = NotificationPreference.objects.update_or_create(
            institution_id=inst_id,
            user_id=target_user_id,
            channel=payload.channel,
            category=payload.category.strip().upper(),
            defaults={"is_opted_in": payload.is_opted_in},
        )
        return PreferenceOut(
            id=pref.id,
            institution_id=pref.institution_id,
            user_id=pref.user_id,
            channel=pref.channel,
            category=pref.category,
            is_opted_in=pref.is_opted_in,
        )


def _has_delivery_consent(
    *,
    institution_id: UUID,
    recipient_user_id: UUID | None,
    recipient_address: str,
    channel: str,
    category: str,
) -> bool:
    # Check user-level preference opt-out first
    if recipient_user_id is not None:
        pref = NotificationPreference.objects.filter(
            institution_id=institution_id,
            user_id=recipient_user_id,
            channel=channel,
            category=category,
        ).first()
        if pref is not None and not pref.is_opted_in:
            return False

    # Check withdrawn DPDP consent for COMMUNICATION purpose if a record exists
    latest_consent = (
        DpdpConsent.objects.filter(
            institution_id=institution_id,
            subject_email=recipient_address.strip().lower(),
            purpose="COMMUNICATION",
        )
        .order_by("-granted_at")
        .first()
    )
    return not (latest_consent is not None and not latest_consent.granted)


def deliver_notification_sync(institution_id: UUID, message_id: UUID) -> NotificationMessage:
    """Deliver a queued notification using the channel adapter with attempt logging & backoff."""
    with tenant_atomic(institution_id):
        msg = NotificationMessage.objects.select_for_update().get(
            institution_id=institution_id, id=message_id
        )
        if msg.status in (
            NotificationMessage.Status.SENT,
            NotificationMessage.Status.SKIPPED_NO_CONSENT,
        ):
            return msg

        adapter = get_channel_adapter(msg.channel)
        msg.attempts += 1
        result = adapter.send(
            recipient=msg.recipient_address,
            subject=msg.subject,
            body=msg.body,
            metadata=dict(msg.metadata or {}),
        )
        NotificationDeliveryAttempt.objects.create(
            institution_id=institution_id,
            message=msg,
            attempt_number=msg.attempts,
            provider=result.provider,
            success=result.success,
            provider_response=result.response_payload,
            error_message=result.error,
        )
        if result.success:
            msg.status = NotificationMessage.Status.SENT
            msg.provider_message_id = result.provider_message_id
            msg.sent_at = timezone.now()
            msg.last_error = ""
        else:
            msg.last_error = result.error
            if msg.attempts >= msg.max_attempts:
                msg.status = NotificationMessage.Status.FAILED
            else:
                backoff = min(300, 2**msg.attempts)
                msg.next_retry_at = timezone.now() + timedelta(seconds=backoff)
        msg.save()
        return msg


def send_notification(
    actor: AuthActor, payload: SendNotificationIn, *, institution_id: UUID | None = None
) -> NotificationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.channel not in Channel.values:
        raise ValidationDomainError(f"Invalid channel: {payload.channel}")
    category = payload.category.strip().upper()

    with tenant_atomic(inst_id):
        tmpl = None
        subject = payload.subject
        body = payload.body
        if payload.template_code:
            tmpl = CommunicationTemplate.objects.filter(
                institution_id=inst_id,
                code=payload.template_code.strip().upper(),
                channel=payload.channel,
                is_active=True,
            ).first()
            if tmpl is None:
                raise NotFoundError("Communication template not found")
            subject = _render_template(tmpl.subject_template, payload.variables)
            body = _render_template(tmpl.body_template, payload.variables)

        if not body.strip():
            raise ValidationDomainError("Notification body cannot be empty")

        allowed = _has_delivery_consent(
            institution_id=inst_id,
            recipient_user_id=payload.recipient_user_id,
            recipient_address=payload.recipient_address,
            channel=payload.channel,
            category=category,
        )
        status = (
            NotificationMessage.Status.QUEUED
            if allowed
            else NotificationMessage.Status.SKIPPED_NO_CONSENT
        )
        msg = NotificationMessage.objects.create(
            institution_id=inst_id,
            channel=payload.channel,
            category=category,
            recipient_user_id=payload.recipient_user_id,
            recipient_address=payload.recipient_address.strip(),
            template=tmpl,
            subject=subject,
            body=body,
            metadata=payload.metadata,
            status=status,
        )

    if allowed:
        from apps.communication.tasks import dispatch_notification_task

        dispatch_notification_task.delay(str(inst_id), str(msg.id))

    with tenant_atomic(inst_id):
        msg.refresh_from_db()
        return _to_notification_out(msg)


def retry_notification(
    actor: AuthActor, message_id: UUID, *, institution_id: UUID | None = None
) -> NotificationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        msg = NotificationMessage.objects.filter(institution_id=inst_id, id=message_id).first()
        if msg is None:
            raise NotFoundError("Notification message not found")
        if msg.status == NotificationMessage.Status.SKIPPED_NO_CONSENT:
            raise ConflictError("Cannot retry message blocked by user consent preference")
        if msg.attempts >= msg.max_attempts:
            msg.max_attempts += 1
            msg.save(update_fields=["max_attempts", "updated_at"])
    deliver_notification_sync(inst_id, message_id)
    with tenant_atomic(inst_id):
        msg = NotificationMessage.objects.get(institution_id=inst_id, id=message_id)
        return _to_notification_out(msg)


def list_notifications(
    actor: AuthActor, *, institution_id: UUID | None = None, status: str | None = None
) -> list[NotificationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = NotificationMessage.objects.filter(institution_id=inst_id)
        if status:
            qs = qs.filter(status=status)
        return [_to_notification_out(m) for m in qs[:100]]


def get_notification_detail(
    actor: AuthActor, message_id: UUID, *, institution_id: UUID | None = None
) -> NotificationDetailOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        msg = NotificationMessage.objects.filter(institution_id=inst_id, id=message_id).first()
        if msg is None:
            raise NotFoundError("Notification message not found")
        attempts = [
            DeliveryAttemptOut(
                id=a.id,
                attempt_number=a.attempt_number,
                provider=a.provider,
                success=a.success,
                error_message=a.error_message,
                attempted_at=a.attempted_at,
            )
            for a in NotificationDeliveryAttempt.objects.filter(institution_id=inst_id, message=msg)
        ]
        return NotificationDetailOut(message=_to_notification_out(msg), delivery_attempts=attempts)


def _create_event_notification(
    event: OutboxEvent, *, category: str, recipient: str, subject: str, body: str
) -> None:
    with tenant_atomic(event.institution_id):
        NotificationMessage.objects.create(
            institution_id=event.institution_id,
            channel=Channel.IN_APP,
            category=category,
            recipient_address=recipient,
            subject=subject,
            body=body,
            metadata={"outbox_event_id": str(event.id), "event_type": event.event_type},
            status=NotificationMessage.Status.SENT,
            sent_at=timezone.now(),
        )


def _on_approval_decided(event: OutboxEvent) -> None:
    """Outbox consumer that logs an in-app notification record on approval completion."""
    _create_event_notification(
        event,
        category="GOVERNANCE",
        recipient="workflow-initiator",
        subject="Approval request updated",
        body=f"Approval request {event.aggregate_id} status: {event.payload.get('status')}",
    )


def _on_generic_domain_event(event: OutboxEvent) -> None:
    """Route domain lifecycle events into centralized IN_APP notification records."""
    event_meta: dict[str, tuple[str, str, str]] = {
        "system.approval.submitted": ("GOVERNANCE", "approvers", "New approval request submitted"),
        "admission.offer.issued": ("ADMISSION", "applicant", "Admission offer issued"),
        "admission.student.enrolled": ("ADMISSION", "student", "Enrollment confirmed"),
        "admission.student.transfer": ("ADMISSION", "registrar", "Student transfer recorded"),
        "admission.student.withdrawal": ("ADMISSION", "registrar", "Student withdrawal recorded"),
        "admission.student.readmission": ("ADMISSION", "registrar", "Student readmission recorded"),
        "examination.results.published": ("EXAM", "students", "Examination results published"),
        "exam.results.published": ("EXAM", "students", "Examination results published"),
        "finance.payment.captured": ("FINANCE", "student", "Payment receipt confirmed"),
        "hr.payroll.processed": ("HR", "finance-team", "Payroll run processed"),
        "graduation.certificate.issued": ("GRADUATION", "graduate", "Certificate issued"),
        "placement.offer.issued": ("PLACEMENT", "student", "Placement offer issued"),
        "alumni.referral.created": ("PLACEMENT", "placement-cell", "New alumni job referral"),
        "student_dev.anti_ragging.reported": (
            "EMERGENCY",
            "anti-ragging-committee",
            "Urgent anti-ragging incident reported",
        ),
        "comm.circular.published": ("CIRCULAR", "institution", "New circular published"),
    }
    category, recipient, subject = event_meta.get(
        event.event_type, ("SYSTEM", "admin", f"Domain event: {event.event_type}")
    )
    _create_event_notification(
        event,
        category=category,
        recipient=recipient,
        subject=subject,
        body=f"Event {event.event_type} for {event.aggregate_type} ({event.aggregate_id}).",
    )


def register_communication_outbox_handlers() -> None:
    register_outbox_handler("system.approval.decided", _on_approval_decided)
    for event_type in (
        "system.approval.submitted",
        "admission.offer.issued",
        "admission.student.enrolled",
        "admission.student.transfer",
        "admission.student.withdrawal",
        "admission.student.readmission",
        "exam.results.published",
        "finance.payment.captured",
        "hr.payroll.processed",
        "graduation.certificate.issued",
        "placement.offer.issued",
        "alumni.referral.created",
        "student_dev.anti_ragging.reported",
        "comm.circular.published",
    ):
        register_outbox_handler(event_type, _on_generic_domain_event)
