from __future__ import annotations

from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.errors import NotFoundError
from apps.core.rls import tenant_atomic
from apps.hr.api import hr_router
from apps.hr.models import Employee, EmployeeDocument
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class EmployeeDocIn(msgspec.Struct):
    employee_id: UUID
    document_id: UUID
    document_type: str


class EmployeeDocOut(msgspec.Struct):
    id: UUID
    employee_id: UUID
    document_id: UUID
    document_type: str
    verified: bool
    verified_by_id: UUID | None


@hr_router.post("/employee-documents", status_code=201, guards=[AllowAny()])
async def link_employee_document(
    actor: Annotated[AuthActor, Depends(require_permission("hr.manage"))],
    payload: EmployeeDocIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EmployeeDocOut:
    def _run() -> EmployeeDocOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            if not Employee.objects.filter(institution_id=inst_id, id=payload.employee_id).exists():
                raise NotFoundError("Employee not found")
            doc = EmployeeDocument.objects.create(
                institution_id=inst_id,
                employee_id=payload.employee_id,
                document_id=payload.document_id,
                document_type=payload.document_type.strip(),
            )
            return EmployeeDocOut(
                id=doc.id,
                employee_id=doc.employee_id,
                document_id=doc.document_id,
                document_type=doc.document_type,
                verified=doc.verified,
                verified_by_id=doc.verified_by_id,
            )

    return await sync_to_async(_run)()


@hr_router.get("/employee-documents", guards=[AllowAny()])
async def list_employee_documents(
    actor: Annotated[AuthActor, Depends(require_permission("hr.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    employee_id: Annotated[UUID | None, Query()] = None,
) -> list[EmployeeDocOut]:
    def _run() -> list[EmployeeDocOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            qs = EmployeeDocument.objects.filter(institution_id=inst_id)
            if employee_id is not None:
                qs = qs.filter(employee_id=employee_id)
            return [
                EmployeeDocOut(
                    id=d.id,
                    employee_id=d.employee_id,
                    document_id=d.document_id,
                    document_type=d.document_type,
                    verified=d.verified,
                    verified_by_id=d.verified_by_id,
                )
                for d in qs
            ]

    return await sync_to_async(_run)()
