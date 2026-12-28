from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


# --- Auth & MFA ---
class LoginIn(msgspec.Struct):
    email: str
    password: str
    totp_code: str = ""
    recovery_code: str = ""


class TokenPairOut(msgspec.Struct):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"  # noqa: S105
    expires_in: int = 900
    session_id: UUID | None = None


class RefreshIn(msgspec.Struct):
    refresh_token: str = ""


class PasswordChangeIn(msgspec.Struct):
    old_password: str
    new_password: str


class PasswordResetRequestIn(msgspec.Struct):
    email: str


class PasswordResetRequestOut(msgspec.Struct):
    status: str
    reset_token_preview: str = ""


class PasswordResetConfirmIn(msgspec.Struct):
    token: str
    new_password: str


class MfaSetupOut(msgspec.Struct):
    secret: str
    provisioning_uri: str


class MfaVerifyIn(msgspec.Struct):
    totp_code: str


class MfaVerifyOut(msgspec.Struct):
    mfa_enabled: bool
    recovery_codes: list[str]


class MfaDisableIn(msgspec.Struct):
    password: str
    totp_code: str = ""
    recovery_code: str = ""


class AuthMeOut(msgspec.Struct):
    user_id: UUID | None
    email: str
    full_name: str
    institution_id: UUID | None
    is_platform_admin: bool
    mfa_enabled: bool
    roles: list[str]
    permissions: list[str]
    auth_type: str


class SessionOut(msgspec.Struct):
    id: UUID
    ip_address: str
    user_agent: str
    expires_at: datetime
    revoked_at: datetime | None
    created_at: datetime


# --- Institutions, Campuses, Departments ---
class InstitutionCreateIn(msgspec.Struct):
    code: str
    name: str
    slug: str
    timezone: str = "Asia/Kolkata"
    dpdp_dpo_email: str = ""
    data_retention_days: int = 2555
    admin_email: str = ""
    admin_password: str = ""
    admin_full_name: str = ""


class InstitutionUpdateIn(msgspec.Struct):
    name: str | None = None
    status: str | None = None
    timezone: str | None = None
    dpdp_dpo_email: str | None = None
    data_retention_days: int | None = None
    settings_json: dict[str, Any] | None = None


class InstitutionOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    slug: str
    status: str
    timezone: str
    dpdp_dpo_email: str
    data_retention_days: int
    settings_json: dict[str, Any]
    created_at: datetime


class CampusCreateIn(msgspec.Struct):
    code: str
    name: str
    address: str = ""
    city: str = ""
    state: str = ""
    country: str = "India"
    pincode: str = ""
    is_main: bool = False


class CampusUpdateIn(msgspec.Struct):
    name: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    pincode: str | None = None
    is_main: bool | None = None
    is_active: bool | None = None


class CampusOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    address: str
    city: str
    state: str
    country: str
    pincode: str
    is_main: bool
    is_active: bool
    created_at: datetime


class CampusPageOut(msgspec.Struct):
    items: list[CampusOut]
    meta: PageMeta


class DepartmentCreateIn(msgspec.Struct):
    code: str
    name: str
    department_type: str = "ACADEMIC"
    campus_id: UUID | None = None
    parent_id: UUID | None = None
    head_user_id: UUID | None = None


class DepartmentUpdateIn(msgspec.Struct):
    name: str | None = None
    department_type: str | None = None
    campus_id: UUID | None = None
    parent_id: UUID | None = None
    head_user_id: UUID | None = None
    is_active: bool | None = None


class DepartmentOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    campus_id: UUID | None
    parent_id: UUID | None
    code: str
    name: str
    department_type: str
    head_user_id: UUID | None
    is_active: bool
    created_at: datetime


class DepartmentPageOut(msgspec.Struct):
    items: list[DepartmentOut]
    meta: PageMeta


# --- Users & RBAC ---
class UserCreateIn(msgspec.Struct):
    email: str
    full_name: str
    password: str
    phone: str = ""
    mfa_enforced: bool = False
    role_codes: list[str] = []


class UserUpdateIn(msgspec.Struct):
    full_name: str | None = None
    phone: str | None = None
    is_active: bool | None = None
    mfa_enforced: bool | None = None


class UserOut(msgspec.Struct):
    id: UUID
    institution_id: UUID | None
    email: str
    full_name: str
    phone: str
    is_active: bool
    is_platform_admin: bool
    mfa_enabled: bool
    mfa_enforced: bool
    created_at: datetime


class UserPageOut(msgspec.Struct):
    items: list[UserOut]
    meta: PageMeta


class PermissionOut(msgspec.Struct):
    id: UUID
    code: str
    module: str
    description: str


class RoleCreateIn(msgspec.Struct):
    code: str
    name: str
    description: str = ""
    permission_codes: list[str] = []


class RoleUpdateIn(msgspec.Struct):
    name: str | None = None
    description: str | None = None
    is_active: bool | None = None


class RolePermissionsSetIn(msgspec.Struct):
    permission_codes: list[str]


class RoleOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    description: str
    is_system_role: bool
    is_active: bool
    permissions: list[str]


class AssignUserRoleIn(msgspec.Struct):
    role_id: UUID
    campus_id: UUID | None = None
    department_id: UUID | None = None
    expires_at: datetime | None = None


class UserRoleOut(msgspec.Struct):
    id: UUID
    user_id: UUID
    role_id: UUID
    role_code: str
    role_name: str
    campus_id: UUID | None
    department_id: UUID | None
    expires_at: datetime | None
    is_active: bool


# --- Approvals, Audit, Documents, API Keys, Backups, DPDP ---
class ApprovalStepIn(msgspec.Struct):
    step_order: int
    role_code: str
    label: str = ""


class ApprovalWorkflowCreateIn(msgspec.Struct):
    code: str
    name: str
    entity_type: str
    steps: list[ApprovalStepIn]


class ApprovalWorkflowOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    code: str
    name: str
    entity_type: str
    steps_config: list[dict[str, Any]]
    is_active: bool


class ApprovalRequestCreateIn(msgspec.Struct):
    workflow_code: str
    entity_type: str
    entity_id: UUID
    title: str
    payload: dict[str, Any] = {}


class ApprovalDecideIn(msgspec.Struct):
    decision: str
    comment: str = ""


class ApprovalDecisionOut(msgspec.Struct):
    id: UUID
    step_order: int
    decided_by_id: UUID
    decision: str
    comment: str
    decided_at: datetime


class ApprovalRequestOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    workflow_id: UUID
    entity_type: str
    entity_id: UUID
    title: str
    payload: dict[str, Any]
    requested_by_id: UUID
    status: str
    current_step: int
    decided_at: datetime | None
    created_at: datetime
    decisions: list[ApprovalDecisionOut] = []


class AuditLogOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    actor_user_id: UUID | None
    actor_email: str
    action: str
    resource_type: str
    resource_id: str
    request_id: str
    ip_address: str
    metadata: dict[str, Any]
    created_at: datetime


class AuditLogPageOut(msgspec.Struct):
    items: list[AuditLogOut]
    meta: PageMeta


class DocumentOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    title: str
    category: str
    entity_type: str
    entity_id: UUID | None
    original_filename: str
    content_type: str
    size_bytes: int
    sha256_hex: str
    object_key: str
    scan_status: str
    scan_detail: str
    created_at: datetime


class DocumentDownloadUrlOut(msgspec.Struct):
    document_id: UUID
    download_url: str
    expires_in: int


class ApiKeyCreateIn(msgspec.Struct):
    name: str
    scopes: list[str]
    expires_in_days: int | None = None


class ApiKeyCreateOut(msgspec.Struct):
    id: UUID
    name: str
    prefix: str
    raw_key: str
    scopes: list[str]
    expires_at: datetime | None
    created_at: datetime


class ApiKeyOut(msgspec.Struct):
    id: UUID
    name: str
    prefix: str
    scopes: list[str]
    is_active: bool
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class WhoAmIOut(msgspec.Struct):
    auth_type: str
    email: str
    institution_id: UUID | None
    permissions: list[str]


class BackupJobCreateIn(msgspec.Struct):
    backup_type: str = "TENANT_EXPORT"


class BackupJobOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    backup_type: str
    status: str
    storage_key: str
    checksum_sha256: str
    size_bytes: int
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str
    created_at: datetime


class DpdpConsentCreateIn(msgspec.Struct):
    subject_email: str
    purpose: str
    version: str = "v1"
    user_id: UUID | None = None


class DpdpConsentOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    user_id: UUID | None
    subject_email: str
    purpose: str
    granted: bool
    version: str
    granted_at: datetime
    withdrawn_at: datetime | None


class DpdpRequestCreateIn(msgspec.Struct):
    request_type: str
    subject_email: str
    reason: str = ""
    subject_user_id: UUID | None = None


class DpdpRequestProcessIn(msgspec.Struct):
    status: str
    resolution_notes: str = ""


class DpdpRequestOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    request_type: str
    subject_user_id: UUID | None
    subject_email: str
    reason: str
    status: str
    resolution_notes: str
    export_object_key: str
    completed_at: datetime | None
    created_at: datetime
