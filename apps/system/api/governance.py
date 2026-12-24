from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router, UploadFile
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, File, Form, Query

from apps.system.auth import AuthActor, require_permission, resolve_actor
from apps.system.schemas import (
    ApiKeyCreateIn,
    ApiKeyCreateOut,
    ApiKeyOut,
    ApprovalDecideIn,
    ApprovalRequestCreateIn,
    ApprovalRequestOut,
    ApprovalWorkflowCreateIn,
    ApprovalWorkflowOut,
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
    WhoAmIOut,
)
from apps.system.services import governance_service

governance_router = Router(prefix="/api/v1/system", tags=["system-governance"])


# --- Approvals ---
@governance_router.post("/approvals/workflows", status_code=201, guards=[AllowAny()])
async def create_workflow(
    actor: Annotated[AuthActor, Depends(require_permission("system.approval.manage"))],
    payload: ApprovalWorkflowCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApprovalWorkflowOut:
    return await sync_to_async(governance_service.create_approval_workflow)(
        actor, payload, institution_id=institution_id
    )


@governance_router.get("/approvals/workflows", guards=[AllowAny()])
async def list_workflows(
    actor: Annotated[AuthActor, Depends(require_permission("system.approval.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ApprovalWorkflowOut]:
    return await sync_to_async(governance_service.list_approval_workflows)(
        actor, institution_id=institution_id
    )


@governance_router.post("/approvals/requests", status_code=201, guards=[AllowAny()])
async def submit_approval_request(
    actor: Annotated[AuthActor, Depends(require_permission("system.approval.submit"))],
    payload: ApprovalRequestCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApprovalRequestOut:
    return await sync_to_async(governance_service.submit_approval_request)(
        actor, payload, institution_id=institution_id
    )


@governance_router.get("/approvals/requests", guards=[AllowAny()])
async def list_approval_requests(
    actor: Annotated[AuthActor, Depends(require_permission("system.approval.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[ApprovalRequestOut]:
    return await sync_to_async(governance_service.list_approval_requests)(
        actor, institution_id=institution_id, status=status
    )


@governance_router.post("/approvals/requests/{request_id}/decide", guards=[AllowAny()])
async def decide_approval_request(
    actor: Annotated[AuthActor, Depends(require_permission("system.approval.decide"))],
    request_id: UUID,
    payload: ApprovalDecideIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApprovalRequestOut:
    return await sync_to_async(governance_service.decide_approval_request)(
        actor, request_id, payload, institution_id=institution_id
    )


# --- Audit Logs ---
@governance_router.get("/audit-logs", guards=[AllowAny()])
async def list_audit_logs(
    actor: Annotated[AuthActor, Depends(require_permission("system.audit.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    action: Annotated[str | None, Query()] = None,
    resource_type: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AuditLogPageOut:
    return await sync_to_async(governance_service.list_audit_logs)(
        actor,
        institution_id=institution_id,
        action=action,
        resource_type=resource_type,
        page=page,
        page_size=page_size,
    )


# --- Documents ---
@governance_router.post("/documents", status_code=201, guards=[AllowAny()])
async def upload_document(
    actor: Annotated[AuthActor, Depends(require_permission("system.document.manage"))],
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form()] = "",
    category: Annotated[str, Form()] = "GENERAL",
    entity_type: Annotated[str, Form()] = "",
    entity_id: Annotated[str, Form()] = "",
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DocumentOut:
    data = await file.read()
    parsed_entity_id = UUID(entity_id) if entity_id.strip() else None
    return await sync_to_async(governance_service.upload_document)(
        actor,
        title=title or file.filename,
        category=category,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        data=data,
        entity_type=entity_type,
        entity_id=parsed_entity_id,
        institution_id=institution_id,
    )


@governance_router.get("/documents", guards=[AllowAny()])
async def list_documents(
    actor: Annotated[AuthActor, Depends(require_permission("system.document.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
) -> list[DocumentOut]:
    return await sync_to_async(governance_service.list_documents)(
        actor, institution_id=institution_id, category=category
    )


@governance_router.get("/documents/{document_id}", guards=[AllowAny()])
async def get_document(
    actor: Annotated[AuthActor, Depends(require_permission("system.document.view"))],
    document_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DocumentOut:
    return await sync_to_async(governance_service.get_document)(
        actor, document_id, institution_id=institution_id
    )


@governance_router.get("/documents/{document_id}/download-url", guards=[AllowAny()])
async def get_document_download_url(
    actor: Annotated[AuthActor, Depends(require_permission("system.document.view"))],
    document_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DocumentDownloadUrlOut:
    return await sync_to_async(governance_service.get_document_download_url)(
        actor, document_id, institution_id=institution_id
    )


@governance_router.delete("/documents/{document_id}", guards=[AllowAny()])
async def delete_document(
    actor: Annotated[AuthActor, Depends(require_permission("system.document.manage"))],
    document_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(governance_service.soft_delete_document)(
        actor, document_id, institution_id=institution_id
    )


# --- API Keys ---
@governance_router.post("/api-keys", status_code=201, guards=[AllowAny()])
async def create_api_key(
    actor: Annotated[AuthActor, Depends(require_permission("system.apikey.manage"))],
    payload: ApiKeyCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ApiKeyCreateOut:
    return await sync_to_async(governance_service.create_api_key)(
        actor, payload, institution_id=institution_id
    )


@governance_router.get("/api-keys", guards=[AllowAny()])
async def list_api_keys(
    actor: Annotated[AuthActor, Depends(require_permission("system.apikey.manage"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[ApiKeyOut]:
    return await sync_to_async(governance_service.list_api_keys)(
        actor, institution_id=institution_id
    )


@governance_router.post("/api-keys/{key_id}/revoke", guards=[AllowAny()])
async def revoke_api_key(
    actor: Annotated[AuthActor, Depends(require_permission("system.apikey.manage"))],
    key_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> dict[str, str]:
    return await sync_to_async(governance_service.revoke_api_key)(
        actor, key_id, institution_id=institution_id
    )


@governance_router.get("/api-keys/whoami", guards=[AllowAny()])
async def api_key_whoami(actor: Annotated[AuthActor, Depends(resolve_actor)]) -> WhoAmIOut:
    return WhoAmIOut(
        auth_type=actor.auth_type,
        email=actor.email,
        institution_id=actor.institution_id,
        permissions=sorted(actor.permissions),
    )


# --- Backups ---
@governance_router.post("/backups", status_code=201, guards=[AllowAny()])
async def trigger_backup(
    actor: Annotated[AuthActor, Depends(require_permission("system.backup.manage"))],
    payload: BackupJobCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> BackupJobOut:
    return await sync_to_async(governance_service.trigger_backup_job)(
        actor, payload, institution_id=institution_id
    )


@governance_router.get("/backups", guards=[AllowAny()])
async def list_backups(
    actor: Annotated[AuthActor, Depends(require_permission("system.backup.manage"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[BackupJobOut]:
    return await sync_to_async(governance_service.list_backup_jobs)(
        actor, institution_id=institution_id
    )


# --- DPDP ---
@governance_router.post("/dpdp/consents", status_code=201, guards=[AllowAny()])
async def record_dpdp_consent(
    actor: Annotated[AuthActor, Depends(require_permission("system.dpdp.manage"))],
    payload: DpdpConsentCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DpdpConsentOut:
    return await sync_to_async(governance_service.record_dpdp_consent)(
        actor, payload, institution_id=institution_id
    )


@governance_router.post("/dpdp/consents/{consent_id}/withdraw", guards=[AllowAny()])
async def withdraw_dpdp_consent(
    actor: Annotated[AuthActor, Depends(require_permission("system.dpdp.manage"))],
    consent_id: UUID,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DpdpConsentOut:
    return await sync_to_async(governance_service.withdraw_dpdp_consent)(
        actor, consent_id, institution_id=institution_id
    )


@governance_router.get("/dpdp/consents", guards=[AllowAny()])
async def list_dpdp_consents(
    actor: Annotated[AuthActor, Depends(require_permission("system.dpdp.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[DpdpConsentOut]:
    return await sync_to_async(governance_service.list_dpdp_consents)(
        actor, institution_id=institution_id
    )


@governance_router.post("/dpdp/requests", status_code=201, guards=[AllowAny()])
async def submit_dpdp_request(
    actor: Annotated[AuthActor, Depends(require_permission("system.dpdp.manage"))],
    payload: DpdpRequestCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DpdpRequestOut:
    return await sync_to_async(governance_service.submit_dpdp_request)(
        actor, payload, institution_id=institution_id
    )


@governance_router.get("/dpdp/requests", guards=[AllowAny()])
async def list_dpdp_requests(
    actor: Annotated[AuthActor, Depends(require_permission("system.dpdp.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[DpdpRequestOut]:
    return await sync_to_async(governance_service.list_dpdp_requests)(
        actor, institution_id=institution_id
    )


@governance_router.post("/dpdp/requests/{request_id}/process", guards=[AllowAny()])
async def process_dpdp_request(
    actor: Annotated[AuthActor, Depends(require_permission("system.dpdp.manage"))],
    request_id: UUID,
    payload: DpdpRequestProcessIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DpdpRequestOut:
    return await sync_to_async(governance_service.process_dpdp_request)(
        actor, request_id, payload, institution_id=institution_id
    )
