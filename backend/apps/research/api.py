from __future__ import annotations

from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django_bolt import Router
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.research import services
from apps.research.schemas import (
    GrantCreateIn,
    GrantOut,
    GrantUtilizeIn,
    PatentCreateIn,
    PatentOut,
    PatentUpdateIn,
    PhdCreateIn,
    PhdOut,
    PhdStageUpdateIn,
    PublicationCreateIn,
    PublicationOut,
)
from apps.system.auth import AuthActor, require_permission

research_router = Router(prefix="/api/v1/research", tags=["research"])


@research_router.post("/grants", status_code=201, guards=[AllowAny()])
async def create_grant(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    payload: GrantCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GrantOut:
    return await sync_to_async(services.create_grant)(actor, payload, institution_id=institution_id)


@research_router.get("/grants", guards=[AllowAny()])
async def list_grants(
    actor: Annotated[AuthActor, Depends(require_permission("research.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    principal_investigator_id: Annotated[UUID | None, Query()] = None,
) -> list[GrantOut]:
    return await sync_to_async(services.list_grants)(
        actor,
        institution_id=institution_id,
        status=status,
        principal_investigator_id=principal_investigator_id,
    )


@research_router.post("/grants/{grant_id}/utilize", guards=[AllowAny()])
async def utilize_grant(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    grant_id: UUID,
    payload: GrantUtilizeIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> GrantOut:
    return await sync_to_async(services.utilize_grant)(
        actor, grant_id, payload, institution_id=institution_id
    )


@research_router.post("/publications", status_code=201, guards=[AllowAny()])
async def record_publication(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    payload: PublicationCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PublicationOut:
    return await sync_to_async(services.record_publication)(
        actor, payload, institution_id=institution_id
    )


@research_router.get("/publications", guards=[AllowAny()])
async def list_publications(
    actor: Annotated[AuthActor, Depends(require_permission("research.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    lead_author_id: Annotated[UUID | None, Query()] = None,
    publication_year: Annotated[int | None, Query()] = None,
    indexing: Annotated[str | None, Query()] = None,
) -> list[PublicationOut]:
    return await sync_to_async(services.list_publications)(
        actor,
        institution_id=institution_id,
        lead_author_id=lead_author_id,
        publication_year=publication_year,
        indexing=indexing,
    )


@research_router.post("/patents", status_code=201, guards=[AllowAny()])
async def record_patent(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    payload: PatentCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PatentOut:
    return await sync_to_async(services.record_patent)(
        actor, payload, institution_id=institution_id
    )


@research_router.get("/patents", guards=[AllowAny()])
async def list_patents(
    actor: Annotated[AuthActor, Depends(require_permission("research.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
) -> list[PatentOut]:
    return await sync_to_async(services.list_patents)(
        actor, institution_id=institution_id, status=status
    )


@research_router.patch("/patents/{patent_id}", guards=[AllowAny()])
async def update_patent(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    patent_id: UUID,
    payload: PatentUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PatentOut:
    return await sync_to_async(services.update_patent_status)(
        actor, patent_id, payload, institution_id=institution_id
    )


@research_router.post("/phd-scholars", status_code=201, guards=[AllowAny()])
async def register_phd(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    payload: PhdCreateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PhdOut:
    return await sync_to_async(services.register_phd_scholar)(
        actor, payload, institution_id=institution_id
    )


@research_router.get("/phd-scholars", guards=[AllowAny()])
async def list_phd_scholars(
    actor: Annotated[AuthActor, Depends(require_permission("research.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    stage: Annotated[str | None, Query()] = None,
    supervisor_user_id: Annotated[UUID | None, Query()] = None,
    scholar_user_id: Annotated[UUID | None, Query()] = None,
) -> list[PhdOut]:
    return await sync_to_async(services.list_phd_scholars)(
        actor,
        institution_id=institution_id,
        stage=stage,
        supervisor_user_id=supervisor_user_id,
        scholar_user_id=scholar_user_id,
    )


@research_router.patch("/phd-scholars/{scholar_id}/stage", guards=[AllowAny()])
async def update_phd_stage(
    actor: Annotated[AuthActor, Depends(require_permission("research.manage"))],
    scholar_id: UUID,
    payload: PhdStageUpdateIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> PhdOut:
    return await sync_to_async(services.update_phd_stage)(
        actor, scholar_id, payload, institution_id=institution_id
    )
