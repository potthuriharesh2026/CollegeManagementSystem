from __future__ import annotations

from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.admission.models import StudentRecord
from apps.core.rls import tenant_atomic
from apps.finance.models import FeeInvoice, VendorBill
from apps.hr.models import Employee
from apps.placement.models import PlacementOffer
from apps.research.models import PatentRecord, Publication
from apps.system.auth import AuthActor, require_permission, resolve_target_institution
from apps.system.models import Campus, DashboardConfig, Department, School, User

system_ext_router = Router(prefix="/api/v1/system", tags=["system"])


class SchoolIn(msgspec.Struct):
    code: str
    name: str
    campus_id: UUID | None = None
    dean_user_id: UUID | None = None


class SchoolOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    campus_id: UUID | None
    dean_user_id: UUID | None
    is_active: bool


class DashboardConfigIn(msgspec.Struct):
    name: str = "Default Dashboard"
    widgets: list[dict[str, object]] = msgspec.field(default_factory=list)
    role_id: UUID | None = None
    is_default: bool = True


class DashboardConfigOut(msgspec.Struct):
    id: UUID
    user_id: UUID | None
    role_id: UUID | None
    name: str
    widgets: list[dict[str, object]]
    is_default: bool


class AnalyticsOverviewOut(msgspec.Struct):
    campuses: int
    schools: int
    departments: int
    users: int
    students: int
    employees: int
    invoices: int
    vendor_bills: int
    placement_offers: int
    publications: int
    patents: int


@system_ext_router.post("/schools", status_code=201, guards=[AllowAny()])
async def create_school(
    actor: Annotated[AuthActor, Depends(require_permission("system.department.manage"))],
    payload: SchoolIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> SchoolOut:
    def _run() -> SchoolOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            s = School.objects.create(
                institution_id=inst_id,
                campus_id=payload.campus_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                dean_user_id=payload.dean_user_id,
            )
            return SchoolOut(
                id=s.id,
                code=s.code,
                name=s.name,
                campus_id=s.campus_id,
                dean_user_id=s.dean_user_id,
                is_active=s.is_active,
            )

    return await sync_to_async(_run)()


@system_ext_router.get("/schools", guards=[AllowAny()])
async def list_schools(
    actor: Annotated[AuthActor, Depends(require_permission("system.department.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[SchoolOut]:
    def _run() -> list[SchoolOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                SchoolOut(
                    id=s.id,
                    code=s.code,
                    name=s.name,
                    campus_id=s.campus_id,
                    dean_user_id=s.dean_user_id,
                    is_active=s.is_active,
                )
                for s in School.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@system_ext_router.put("/dashboards/me", guards=[AllowAny()])
async def save_my_dashboard(
    actor: Annotated[AuthActor, Depends(require_permission("system.institution.view"))],
    payload: DashboardConfigIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> DashboardConfigOut:
    def _run() -> DashboardConfigOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            cfg, _ = DashboardConfig.objects.update_or_create(
                institution_id=inst_id,
                user_id=actor.user_id,
                name=payload.name.strip(),
                defaults={
                    "role_id": payload.role_id,
                    "widgets": list(payload.widgets),
                    "is_default": payload.is_default,
                },
            )
            return DashboardConfigOut(
                id=cfg.id,
                user_id=cfg.user_id,
                role_id=cfg.role_id,
                name=cfg.name,
                widgets=list(cfg.widgets or []),
                is_default=cfg.is_default,
            )

    return await sync_to_async(_run)()


@system_ext_router.get("/dashboards/me", guards=[AllowAny()])
async def list_my_dashboards(
    actor: Annotated[AuthActor, Depends(require_permission("system.institution.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[DashboardConfigOut]:
    def _run() -> list[DashboardConfigOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                DashboardConfigOut(
                    id=c.id,
                    user_id=c.user_id,
                    role_id=c.role_id,
                    name=c.name,
                    widgets=list(c.widgets or []),
                    is_default=c.is_default,
                )
                for c in DashboardConfig.objects.filter(
                    institution_id=inst_id, user_id=actor.user_id
                )
            ]

    return await sync_to_async(_run)()


@system_ext_router.get("/analytics/overview", guards=[AllowAny()])
async def get_analytics_overview(
    actor: Annotated[AuthActor, Depends(require_permission("system.institution.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AnalyticsOverviewOut:
    def _run() -> AnalyticsOverviewOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return AnalyticsOverviewOut(
                campuses=Campus.objects.filter(institution_id=inst_id).count(),
                schools=School.objects.filter(institution_id=inst_id).count(),
                departments=Department.objects.filter(institution_id=inst_id).count(),
                users=User.objects.filter(institution_id=inst_id, deleted_at__isnull=True).count(),
                students=StudentRecord.objects.filter(institution_id=inst_id).count(),
                employees=Employee.objects.filter(institution_id=inst_id).count(),
                invoices=FeeInvoice.objects.filter(institution_id=inst_id).count(),
                vendor_bills=VendorBill.objects.filter(institution_id=inst_id).count(),
                placement_offers=PlacementOffer.objects.filter(institution_id=inst_id).count(),
                publications=Publication.objects.filter(institution_id=inst_id).count(),
                patents=PatentRecord.objects.filter(institution_id=inst_id).count(),
            )

    return await sync_to_async(_run)()
