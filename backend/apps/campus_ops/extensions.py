from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.campus_ops.api import campus_ops_router
from apps.campus_ops.models import Asset, Laboratory, PurchaseOrder
from apps.core.rls import tenant_atomic
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class PurchaseOrderIn(msgspec.Struct):
    po_number: str
    vendor_id: UUID
    total_amount: str
    department_id: UUID | None = None
    items: list[dict[str, object]] = msgspec.field(default_factory=list)


class PurchaseOrderOut(msgspec.Struct):
    id: UUID
    po_number: str
    vendor_id: UUID
    department_id: UUID | None
    total_amount: str
    status: str


class AssetIn(msgspec.Struct):
    asset_tag: str
    name: str
    category: str = "EQUIPMENT"
    department_id: UUID | None = None
    custodian_user_id: UUID | None = None
    purchase_cost: str = "0.00"
    purchase_date: date | None = None


class AssetOut(msgspec.Struct):
    id: UUID
    asset_tag: str
    name: str
    category: str
    department_id: UUID | None
    custodian_user_id: UUID | None
    purchase_cost: str
    status: str


class LabIn(msgspec.Struct):
    code: str
    name: str
    department_id: UUID | None = None
    facility_id: UUID | None = None
    capacity: int = 30
    incharge_user_id: UUID | None = None


class LabOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    department_id: UUID | None
    facility_id: UUID | None
    capacity: int
    incharge_user_id: UUID | None
    is_active: bool


@campus_ops_router.post("/purchase-orders", status_code=201, guards=[AllowAny()])
async def create_purchase_order(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: PurchaseOrderIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PurchaseOrderOut:
    def _run() -> PurchaseOrderOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            po = PurchaseOrder.objects.create(
                institution_id=inst_id,
                po_number=payload.po_number.strip(),
                vendor_id=payload.vendor_id,
                department_id=payload.department_id,
                items=list(payload.items),
                total_amount=Decimal(payload.total_amount),
            )
            return PurchaseOrderOut(
                id=po.id,
                po_number=po.po_number,
                vendor_id=po.vendor_id,
                department_id=po.department_id,
                total_amount=f"{po.total_amount:.2f}",
                status=po.status,
            )

    return await sync_to_async(_run)()


@campus_ops_router.get("/purchase-orders", guards=[AllowAny()])
async def list_purchase_orders(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[PurchaseOrderOut]:
    def _run() -> list[PurchaseOrderOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                PurchaseOrderOut(
                    id=po.id,
                    po_number=po.po_number,
                    vendor_id=po.vendor_id,
                    department_id=po.department_id,
                    total_amount=f"{po.total_amount:.2f}",
                    status=po.status,
                )
                for po in PurchaseOrder.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@campus_ops_router.post("/assets", status_code=201, guards=[AllowAny()])
async def create_asset(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: AssetIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AssetOut:
    def _run() -> AssetOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            a = Asset.objects.create(
                institution_id=inst_id,
                asset_tag=payload.asset_tag.strip(),
                name=payload.name.strip(),
                category=payload.category.strip().upper(),
                department_id=payload.department_id,
                custodian_user_id=payload.custodian_user_id,
                purchase_cost=Decimal(payload.purchase_cost),
                purchase_date=payload.purchase_date,
            )
            return AssetOut(
                id=a.id,
                asset_tag=a.asset_tag,
                name=a.name,
                category=a.category,
                department_id=a.department_id,
                custodian_user_id=a.custodian_user_id,
                purchase_cost=f"{a.purchase_cost:.2f}",
                status=a.status,
            )

    return await sync_to_async(_run)()


@campus_ops_router.get("/assets", guards=[AllowAny()])
async def list_assets(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[AssetOut]:
    def _run() -> list[AssetOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                AssetOut(
                    id=a.id,
                    asset_tag=a.asset_tag,
                    name=a.name,
                    category=a.category,
                    department_id=a.department_id,
                    custodian_user_id=a.custodian_user_id,
                    purchase_cost=f"{a.purchase_cost:.2f}",
                    status=a.status,
                )
                for a in Asset.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@campus_ops_router.post("/laboratories", status_code=201, guards=[AllowAny()])
async def create_laboratory(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.manage"))],
    payload: LabIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> LabOut:
    def _run() -> LabOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            lab = Laboratory.objects.create(
                institution_id=inst_id,
                code=payload.code.strip().upper(),
                name=payload.name.strip(),
                department_id=payload.department_id,
                facility_id=payload.facility_id,
                capacity=payload.capacity,
                incharge_user_id=payload.incharge_user_id,
            )
            return LabOut(
                id=lab.id,
                code=lab.code,
                name=lab.name,
                department_id=lab.department_id,
                facility_id=lab.facility_id,
                capacity=lab.capacity,
                incharge_user_id=lab.incharge_user_id,
                is_active=lab.is_active,
            )

    return await sync_to_async(_run)()


@campus_ops_router.get("/laboratories", guards=[AllowAny()])
async def list_laboratories(
    actor: Annotated[AuthActor, Depends(require_permission("campus_ops.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[LabOut]:
    def _run() -> list[LabOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                LabOut(
                    id=lab.id,
                    code=lab.code,
                    name=lab.name,
                    department_id=lab.department_id,
                    facility_id=lab.facility_id,
                    capacity=lab.capacity,
                    incharge_user_id=lab.incharge_user_id,
                    is_active=lab.is_active,
                )
                for lab in Laboratory.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()
