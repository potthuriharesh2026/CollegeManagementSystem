from __future__ import annotations

import json
import uuid
from datetime import timedelta
from uuid import UUID

from django.db import IntegrityError
from django.utils import timezone

from apps.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.pagination import build_page_meta
from apps.core.rls import tenant_atomic
from apps.core.storage import (
    S3StorageBackend,
    compute_sha256,
    get_malware_scanner,
    get_storage_backend,
    validate_upload,
)
from apps.system.audit import record_audit
from apps.system.auth import AuthActor, generate_api_key_material, resolve_target_institution
from apps.system.models import (
    ApiKey,
    ApprovalDecision,
    ApprovalRequest,
    ApprovalWorkflow,
    AuditLog,
    BackupJob,
    Document,
    DpdpConsent,
    DpdpDataRequest,
    User,
    UserSession,
)
from apps.system.schemas import (
    ApiKeyCreateIn,
    ApiKeyCreateOut,
    ApiKeyOut,
    ApprovalDecideIn,
    ApprovalDecisionOut,
    ApprovalRequestCreateIn,
    ApprovalRequestOut,
    ApprovalWorkflowCreateIn,
    ApprovalWorkflowOut,
    AuditLogOut,
    AuditLogPageOut,
    BackupJobCreateIn,
    BackupJobOut,
    DocumentDownloadUrlOut,
    DocumentOut,
    DpdpConsentCreateIn,
    DpdpConsentOut,
    DpdpRequestCreateIn,
    DpdpRequestOut,
    DpdpRequestProcessIn,
)


def _to_workflow_out(wf: ApprovalWorkflow) -> ApprovalWorkflowOut:
    return ApprovalWorkflowOut(
        id=wf.id,
        institution_id=wf.institution_id,
        code=wf.code,
        name=wf.name,
        entity_type=wf.entity_type,
        steps_config=list(wf.steps_config or []),
        is_active=wf.is_active,
    )


def _to_approval_req_out(req: ApprovalRequest) -> ApprovalRequestOut:
    decisions = [
        ApprovalDecisionOut(
            id=d.id,
            step_order=d.step_order,
            decided_by_id=d.decided_by_id,
            decision=d.decision,
            comment=d.comment,
            decided_at=d.decided_at,
        )
        for d in req.decisions.all()
    ]
    return ApprovalRequestOut(
        id=req.id,
        institution_id=req.institution_id,
        workflow_id=req.workflow_id,
        entity_type=req.entity_type,
        entity_id=req.entity_id,
        title=req.title,
        payload=dict(req.payload or {}),
        requested_by_id=req.requested_by_id,
        status=req.status,
        current_step=req.current_step,
        decided_at=req.decided_at,
        created_at=req.created_at,
        decisions=decisions,
    )


def _to_document_out(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        institution_id=doc.institution_id,
        title=doc.title,
        category=doc.category,
        entity_type=doc.entity_type,
        entity_id=doc.entity_id,
        original_filename=doc.original_filename,
        content_type=doc.content_type,
        size_bytes=doc.size_bytes,
        sha256_hex=doc.sha256_hex,
        object_key=doc.object_key,
        scan_status=doc.scan_status,
        scan_detail=doc.scan_detail,
        created_at=doc.created_at,
    )


# --- Approval Workflows ---
def create_approval_workflow(
    actor: AuthActor, payload: ApprovalWorkflowCreateIn, *, institution_id: UUID | None = None
) -> ApprovalWorkflowOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if not payload.steps:
        raise ValidationDomainError("Approval workflow must define at least one step")
    steps_sorted = sorted(payload.steps, key=lambda s: s.step_order)
    steps_config = [
        {"step_order": idx + 1, "role_code": s.role_code.strip().upper(), "label": s.label}
        for idx, s in enumerate(steps_sorted)
    ]
    try:
        with tenant_atomic(inst_id):
            wf = ApprovalWorkflow.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                entity_type=payload.entity_type.strip(),
                steps_config=steps_config,
            )
            record_audit(
                institution_id=inst_id,
                action="approval_workflow.created",
                resource_type="ApprovalWorkflow",
                resource_id=wf.id,
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
            )
            return _to_workflow_out(wf)
    except IntegrityError as exc:
        raise ConflictError("Approval workflow code already exists") from exc


def list_approval_workflows(
    actor: AuthActor, *, institution_id: UUID | None = None
) -> list[ApprovalWorkflowOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ApprovalWorkflow.objects.filter(institution_id=inst_id)
        return [_to_workflow_out(w) for w in qs]


def submit_approval_request(
    actor: AuthActor, payload: ApprovalRequestCreateIn, *, institution_id: UUID | None = None
) -> ApprovalRequestOut:
    if actor.user_id is None:
        raise ForbiddenError("Submitting approval requests requires a user actor")
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        wf = ApprovalWorkflow.objects.filter(
            institution_id=inst_id, code=payload.workflow_code.strip().upper(), is_active=True
        ).first()
        if wf is None:
            raise NotFoundError("Approval workflow not found")
        req = ApprovalRequest.objects.create(
            institution_id=inst_id,
            workflow=wf,
            entity_type=payload.entity_type.strip(),
            entity_id=payload.entity_id,
            title=payload.title.strip(),
            payload=payload.payload,
            requested_by_id=actor.user_id,
        )
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="system.approval.submitted",
            aggregate_type="ApprovalRequest",
            aggregate_id=req.id,
            payload={"workflow_code": wf.code, "entity_id": str(req.entity_id)},
        )
        record_audit(
            institution_id=inst_id,
            action="approval.submitted",
            resource_type="ApprovalRequest",
            resource_id=req.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_approval_req_out(req)


def list_approval_requests(
    actor: AuthActor, *, institution_id: UUID | None = None, status: str | None = None
) -> list[ApprovalRequestOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ApprovalRequest.objects.prefetch_related("decisions").filter(institution_id=inst_id)
        if status:
            qs = qs.filter(status=status)
        return [_to_approval_req_out(r) for r in qs]


def decide_approval_request(
    actor: AuthActor,
    request_id: UUID,
    payload: ApprovalDecideIn,
    *,
    institution_id: UUID | None = None,
) -> ApprovalRequestOut:
    if actor.user_id is None:
        raise ForbiddenError("Deciding approval requests requires a user actor")
    if payload.decision not in ApprovalDecision.Decision.values:
        raise ValidationDomainError(f"Invalid decision: {payload.decision}")
    inst_id = resolve_target_institution(actor, institution_id)

    with tenant_atomic(inst_id):
        req = (
            ApprovalRequest.objects.select_for_update()
            .select_related("workflow")
            .filter(institution_id=inst_id, id=request_id)
            .first()
        )
        if req is None:
            raise NotFoundError("Approval request not found")
        if req.status != ApprovalRequest.Status.PENDING:
            raise ConflictError(f"Approval request is already {req.status}")
        if req.requested_by_id == actor.user_id:
            raise ForbiddenError("Requesters cannot approve or reject their own approval requests")

        steps = list(req.workflow.steps_config or [])
        current_step_cfg = next(
            (s for s in steps if int(s.get("step_order", 0)) == req.current_step), None
        )
        if current_step_cfg is None:
            raise ValidationDomainError("Invalid workflow step configuration")

        required_role = str(current_step_cfg.get("role_code", "")).upper()
        if not actor.is_platform_admin and required_role and required_role not in actor.role_codes:
            raise ForbiddenError(f"Step {req.current_step} requires role {required_role}")

        ApprovalDecision.objects.create(
            institution_id=inst_id,
            approval_request=req,
            step_order=req.current_step,
            decided_by_id=actor.user_id,
            decision=payload.decision,
            comment=payload.comment,
        )

        if payload.decision == ApprovalDecision.Decision.REJECTED:
            req.status = ApprovalRequest.Status.REJECTED
            req.decided_at = timezone.now()
        elif req.current_step >= len(steps):
            req.status = ApprovalRequest.Status.APPROVED
            req.decided_at = timezone.now()
        else:
            req.current_step += 1

        req.save(update_fields=["status", "current_step", "decided_at", "updated_at"])
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="system.approval.decided",
            aggregate_type="ApprovalRequest",
            aggregate_id=req.id,
            payload={"status": req.status, "step": req.current_step, "decision": payload.decision},
        )
        record_audit(
            institution_id=inst_id,
            action="approval.decided",
            resource_type="ApprovalRequest",
            resource_id=req.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"decision": payload.decision, "status": req.status},
        )
        return _to_approval_req_out(req)


# --- Audit Logs ---
def list_audit_logs(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> AuditLogPageOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 100))
    with tenant_atomic(inst_id):
        qs = AuditLog.objects.filter(institution_id=inst_id)
        if action:
            qs = qs.filter(action=action)
        if resource_type:
            qs = qs.filter(resource_type=resource_type)
        total = qs.count()
        offset = (safe_page - 1) * safe_size
        items = [
            AuditLogOut(
                id=row.id,
                institution_id=row.institution_id,
                actor_user_id=row.actor_user_id,
                actor_email=row.actor_email,
                action=row.action,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                request_id=row.request_id,
                ip_address=row.ip_address,
                metadata=dict(row.metadata or {}),
                created_at=row.created_at,
            )
            for row in qs[offset : offset + safe_size]
        ]
    return AuditLogPageOut(
        items=items, meta=build_page_meta(page=safe_page, page_size=safe_size, total=total)
    )


# --- Documents ---
def upload_document(
    actor: AuthActor,
    *,
    title: str,
    category: str,
    filename: str,
    content_type: str,
    data: bytes,
    entity_type: str = "",
    entity_id: UUID | None = None,
    institution_id: UUID | None = None,
) -> DocumentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    safe_name, normalized_mime = validate_upload(
        filename=filename, content_type=content_type, size_bytes=len(data)
    )
    scan_result = get_malware_scanner().scan_bytes(data)
    if not scan_result.clean:
        with tenant_atomic(inst_id):
            record_audit(
                institution_id=inst_id,
                action="document.malware_blocked",
                resource_type="Document",
                actor_user_id=actor.user_id,
                actor_email=actor.email,
                ip_address=actor.ip_address,
                metadata={"filename": safe_name, "detail": scan_result.detail},
            )
        raise ValidationDomainError(f"Uploaded file failed malware scan: {scan_result.detail}")

    doc_id = uuid.uuid4()
    object_key = S3StorageBackend.build_object_key(
        institution_id=inst_id, document_id=doc_id, safe_filename=safe_name
    )
    sha256_hex = compute_sha256(data)
    get_storage_backend().put_bytes(key=object_key, data=data, content_type=normalized_mime)

    with tenant_atomic(inst_id):
        doc = Document.objects.create(
            id=doc_id,
            institution_id=inst_id,
            title=title.strip() or safe_name,
            category=category.strip().upper() or "GENERAL",
            entity_type=entity_type.strip(),
            entity_id=entity_id,
            original_filename=safe_name,
            content_type=normalized_mime,
            size_bytes=len(data),
            sha256_hex=sha256_hex,
            object_key=object_key,
            scan_status=Document.ScanStatus.CLEAN,
            scan_detail=scan_result.detail,
            uploaded_by_id=actor.user_id,
        )
        record_audit(
            institution_id=inst_id,
            action="document.uploaded",
            resource_type="Document",
            resource_id=doc.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"filename": safe_name, "size_bytes": len(data)},
        )
        return _to_document_out(doc)


def list_documents(
    actor: AuthActor, *, institution_id: UUID | None = None, category: str | None = None
) -> list[DocumentOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Document.objects.filter(institution_id=inst_id, is_deleted=False)
        if category:
            qs = qs.filter(category=category.strip().upper())
        return [_to_document_out(d) for d in qs[:100]]


def get_document(
    actor: AuthActor, document_id: UUID, *, institution_id: UUID | None = None
) -> DocumentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        doc = Document.objects.filter(
            institution_id=inst_id, id=document_id, is_deleted=False
        ).first()
        if doc is None:
            raise NotFoundError("Document not found")
        return _to_document_out(doc)


def get_document_download_url(
    actor: AuthActor, document_id: UUID, *, institution_id: UUID | None = None
) -> DocumentDownloadUrlOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        doc = Document.objects.filter(
            institution_id=inst_id, id=document_id, is_deleted=False
        ).first()
        if doc is None:
            raise NotFoundError("Document not found")
        ttl = 300
        url = get_storage_backend().generate_download_url(key=doc.object_key, expires_in=ttl)
        return DocumentDownloadUrlOut(document_id=doc.id, download_url=url, expires_in=ttl)


def soft_delete_document(
    actor: AuthActor, document_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        doc = Document.objects.filter(
            institution_id=inst_id, id=document_id, is_deleted=False
        ).first()
        if doc is None:
            raise NotFoundError("Document not found")
        doc.is_deleted = True
        doc.save(update_fields=["is_deleted", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="document.deleted",
            resource_type="Document",
            resource_id=doc.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
    return {"status": "deleted"}


# --- API Keys ---
def create_api_key(
    actor: AuthActor, payload: ApiKeyCreateIn, *, institution_id: UUID | None = None
) -> ApiKeyCreateOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if not payload.scopes:
        raise ValidationDomainError("API key must specify at least one permission scope")
    raw_key, prefix, key_hash = generate_api_key_material(inst_id)
    expires_at = (
        timezone.now() + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days is not None
        else None
    )
    with tenant_atomic(inst_id):
        api_key = ApiKey.objects.create(
            institution_id=inst_id,
            name=payload.name.strip(),
            prefix=prefix,
            key_hash=key_hash,
            scopes=sorted(set(payload.scopes)),
            created_by_id=actor.user_id,
            expires_at=expires_at,
        )
        record_audit(
            institution_id=inst_id,
            action="apikey.created",
            resource_type="ApiKey",
            resource_id=api_key.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"prefix": prefix, "scopes": api_key.scopes},
        )
        return ApiKeyCreateOut(
            id=api_key.id,
            name=api_key.name,
            prefix=api_key.prefix,
            raw_key=raw_key,
            scopes=list(api_key.scopes),
            expires_at=api_key.expires_at,
            created_at=api_key.created_at,
        )


def list_api_keys(actor: AuthActor, *, institution_id: UUID | None = None) -> list[ApiKeyOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [
            ApiKeyOut(
                id=k.id,
                name=k.name,
                prefix=k.prefix,
                scopes=list(k.scopes),
                is_active=k.is_active,
                expires_at=k.expires_at,
                last_used_at=k.last_used_at,
                revoked_at=k.revoked_at,
                created_at=k.created_at,
            )
            for k in ApiKey.objects.filter(institution_id=inst_id)
        ]


def revoke_api_key(
    actor: AuthActor, key_id: UUID, *, institution_id: UUID | None = None
) -> dict[str, str]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        key = ApiKey.objects.filter(
            institution_id=inst_id, id=key_id, revoked_at__isnull=True
        ).first()
        if key is None:
            raise NotFoundError("API key not found")
        key.is_active = False
        key.revoked_at = timezone.now()
        key.save(update_fields=["is_active", "revoked_at", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="apikey.revoked",
            resource_type="ApiKey",
            resource_id=key.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
    return {"status": "revoked"}


# --- Backups ---
def _to_backup_out(job: BackupJob) -> BackupJobOut:
    return BackupJobOut(
        id=job.id,
        institution_id=job.institution_id,
        backup_type=job.backup_type,
        status=job.status,
        storage_key=job.storage_key,
        checksum_sha256=job.checksum_sha256,
        size_bytes=job.size_bytes,
        started_at=job.started_at,
        completed_at=job.completed_at,
        error_message=job.error_message,
        created_at=job.created_at,
    )


def execute_backup_job_sync(institution_id: UUID, job_id: UUID) -> BackupJob:
    """Execute a real compressed logical tenant backup archive and upload to object storage."""
    import gzip

    from apps.admission.models import StudentRecord
    from apps.finance.models import FeeInvoice
    from apps.hr.models import Employee

    with tenant_atomic(institution_id):
        job = BackupJob.objects.select_for_update().get(institution_id=institution_id, id=job_id)
        job.status = BackupJob.Status.RUNNING
        job.started_at = timezone.now()
        job.save(update_fields=["status", "started_at", "updated_at"])

        students = list(
            StudentRecord.objects.filter(institution_id=institution_id).values(
                "id", "admission_number", "full_name", "email", "status"
            )
        )
        employees = list(
            Employee.objects.filter(institution_id=institution_id).values(
                "id", "employee_code", "full_name", "email", "status"
            )
        )
        invoices = list(
            FeeInvoice.objects.filter(institution_id=institution_id).values(
                "id", "invoice_number", "student_user_id", "total_amount", "paid_amount", "status"
            )
        )
        documents = list(
            Document.objects.filter(institution_id=institution_id, is_deleted=False).values(
                "id", "original_filename", "object_key", "sha256_hex", "size_bytes"
            )
        )
        audit_logs = list(
            AuditLog.objects.filter(institution_id=institution_id)
            .order_by("-created_at")[:5000]
            .values("id", "action", "resource_type", "resource_id", "actor_email", "created_at")
        )
        export_payload = {
            "institution_id": str(institution_id),
            "backup_job_id": str(job.id),
            "backup_type": job.backup_type,
            "generated_at": timezone.now().isoformat(),
            "counts": {
                "students": len(students),
                "employees": len(employees),
                "invoices": len(invoices),
                "documents": len(documents),
                "audit_logs": len(audit_logs),
            },
            "data": {
                "students": students,
                "employees": employees,
                "invoices": invoices,
                "documents": documents,
                "audit_logs": audit_logs,
            },
        }
        raw_bytes = gzip.compress(
            json.dumps(export_payload, sort_keys=True, default=str).encode("utf-8")
        )
        key = f"tenants/{institution_id}/backups/{job.id}.json.gz"
        get_storage_backend().put_bytes(
            key=key, data=raw_bytes, content_type="application/gzip"
        )
        job.storage_key = key
        job.checksum_sha256 = compute_sha256(raw_bytes)
        job.size_bytes = len(raw_bytes)
        job.status = BackupJob.Status.COMPLETED
        job.completed_at = timezone.now()
        job.save(
            update_fields=[
                "storage_key",
                "checksum_sha256",
                "size_bytes",
                "status",
                "completed_at",
                "updated_at",
            ]
        )
        return job


def trigger_backup_job(
    actor: AuthActor, payload: BackupJobCreateIn, *, institution_id: UUID | None = None
) -> BackupJobOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.backup_type not in BackupJob.BackupType.values:
        raise ValidationDomainError(f"Invalid backup_type: {payload.backup_type}")

    from apps.system.tasks import run_tenant_backup_task

    with tenant_atomic(inst_id):
        job = BackupJob.objects.create(
            institution_id=inst_id,
            backup_type=payload.backup_type,
            requested_by_id=actor.user_id,
        )
        record_audit(
            institution_id=inst_id,
            action="backup.triggered",
            resource_type="BackupJob",
            resource_id=job.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
    run_tenant_backup_task.delay(str(inst_id), str(job.id))
    with tenant_atomic(inst_id):
        job.refresh_from_db()
        return _to_backup_out(job)


def list_backup_jobs(actor: AuthActor, *, institution_id: UUID | None = None) -> list[BackupJobOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [_to_backup_out(j) for j in BackupJob.objects.filter(institution_id=inst_id)]


# --- DPDP Compliance ---
def _to_consent_out(consent: DpdpConsent) -> DpdpConsentOut:
    return DpdpConsentOut(
        id=consent.id,
        institution_id=consent.institution_id,
        user_id=consent.user_id,
        subject_email=consent.subject_email,
        purpose=consent.purpose,
        granted=consent.granted,
        version=consent.version,
        granted_at=consent.granted_at,
        withdrawn_at=consent.withdrawn_at,
    )


def _to_dpdp_req_out(req: DpdpDataRequest) -> DpdpRequestOut:
    return DpdpRequestOut(
        id=req.id,
        institution_id=req.institution_id,
        request_type=req.request_type,
        subject_user_id=req.subject_user_id,
        subject_email=req.subject_email,
        reason=req.reason,
        status=req.status,
        resolution_notes=req.resolution_notes,
        export_object_key=req.export_object_key,
        completed_at=req.completed_at,
        created_at=req.created_at,
    )


def record_dpdp_consent(
    actor: AuthActor, payload: DpdpConsentCreateIn, *, institution_id: UUID | None = None
) -> DpdpConsentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        consent = DpdpConsent.objects.create(
            institution_id=inst_id,
            user_id=payload.user_id,
            subject_email=payload.subject_email.strip().lower(),
            purpose=payload.purpose.strip().upper(),
            granted=True,
            version=payload.version,
            ip_address=actor.ip_address,
        )
        record_audit(
            institution_id=inst_id,
            action="dpdp.consent_recorded",
            resource_type="DpdpConsent",
            resource_id=consent.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"purpose": consent.purpose},
        )
        return _to_consent_out(consent)


def withdraw_dpdp_consent(
    actor: AuthActor, consent_id: UUID, *, institution_id: UUID | None = None
) -> DpdpConsentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        consent = DpdpConsent.objects.filter(institution_id=inst_id, id=consent_id).first()
        if consent is None:
            raise NotFoundError("DPDP consent record not found")
        consent.granted = False
        consent.withdrawn_at = timezone.now()
        consent.save(update_fields=["granted", "withdrawn_at", "updated_at"])
        record_audit(
            institution_id=inst_id,
            action="dpdp.consent_withdrawn",
            resource_type="DpdpConsent",
            resource_id=consent.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
        )
        return _to_consent_out(consent)


def list_dpdp_consents(
    actor: AuthActor, *, institution_id: UUID | None = None
) -> list[DpdpConsentOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [_to_consent_out(c) for c in DpdpConsent.objects.filter(institution_id=inst_id)]


def submit_dpdp_request(
    actor: AuthActor, payload: DpdpRequestCreateIn, *, institution_id: UUID | None = None
) -> DpdpRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.request_type not in DpdpDataRequest.RequestType.values:
        raise ValidationDomainError(f"Invalid request_type: {payload.request_type}")
    with tenant_atomic(inst_id):
        req = DpdpDataRequest.objects.create(
            institution_id=inst_id,
            request_type=payload.request_type,
            subject_user_id=payload.subject_user_id,
            subject_email=payload.subject_email.strip().lower(),
            reason=payload.reason,
        )
        record_audit(
            institution_id=inst_id,
            action="dpdp.request_submitted",
            resource_type="DpdpDataRequest",
            resource_id=req.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"request_type": req.request_type},
        )
        return _to_dpdp_req_out(req)


def process_dpdp_request(
    actor: AuthActor,
    request_id: UUID,
    payload: DpdpRequestProcessIn,
    *,
    institution_id: UUID | None = None,
) -> DpdpRequestOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in DpdpDataRequest.Status.values:
        raise ValidationDomainError(f"Invalid status: {payload.status}")

    with tenant_atomic(inst_id):
        req = (
            DpdpDataRequest.objects.select_for_update()
            .filter(institution_id=inst_id, id=request_id)
            .first()
        )
        if req is None:
            raise NotFoundError("DPDP data request not found")

        if payload.status == DpdpDataRequest.Status.COMPLETED:
            if req.request_type == DpdpDataRequest.RequestType.ACCESS:
                export_data = json.dumps(
                    {
                        "subject_email": req.subject_email,
                        "consents": list(
                            DpdpConsent.objects.filter(
                                institution_id=inst_id, subject_email=req.subject_email
                            ).values("purpose", "granted", "version", "granted_at", "withdrawn_at")
                        ),
                    },
                    default=str,
                ).encode("utf-8")
                key = f"tenants/{inst_id}/dpdp/{req.id}.json"
                get_storage_backend().put_bytes(
                    key=key, data=export_data, content_type="application/json"
                )
                req.export_object_key = key
            elif (
                req.request_type == DpdpDataRequest.RequestType.ERASURE
                and req.subject_user_id is not None
            ):
                subject = User.objects.filter(
                    id=req.subject_user_id, institution_id=inst_id
                ).first()
                if subject is not None:
                    subject.email = f"erased+{subject.id}@anonymized.local"
                    subject.full_name = "Erased Data Principal"
                    subject.phone = ""
                    subject.is_active = False
                    subject.deleted_at = timezone.now()
                    subject.token_version += 1
                    subject.save()
                    UserSession.objects.filter(user_id=subject.id, revoked_at__isnull=True).update(
                        revoked_at=timezone.now(),
                        revoked_reason="dpdp_erasure",
                    )
            req.completed_at = timezone.now()

        req.status = payload.status
        req.resolution_notes = payload.resolution_notes
        req.processed_by_id = actor.user_id
        req.save()
        record_audit(
            institution_id=inst_id,
            action="dpdp.request_processed",
            resource_type="DpdpDataRequest",
            resource_id=req.id,
            actor_user_id=actor.user_id,
            actor_email=actor.email,
            ip_address=actor.ip_address,
            metadata={"status": req.status, "request_type": req.request_type},
        )
        return _to_dpdp_req_out(req)


def list_dpdp_requests(
    actor: AuthActor, *, institution_id: UUID | None = None
) -> list[DpdpRequestOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        return [_to_dpdp_req_out(r) for r in DpdpDataRequest.objects.filter(institution_id=inst_id)]
