from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError

from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.research.models import PatentRecord, PhdScholar, Publication, ResearchGrant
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
from apps.system.auth import AuthActor, resolve_target_institution


def _grant_out(g: ResearchGrant) -> GrantOut:
    return GrantOut(
        id=g.id,
        grant_code=g.grant_code,
        title=g.title,
        funding_agency=g.funding_agency,
        sanctioned_amount=float(g.sanctioned_amount),
        utilized_amount=float(g.utilized_amount),
        status=g.status,
    )


def _pub_out(p: Publication) -> PublicationOut:
    return PublicationOut(
        id=p.id,
        title=p.title,
        journal_or_conference=p.journal_or_conference,
        indexing=p.indexing,
        publication_year=p.publication_year,
        doi=p.doi,
        lead_author_id=p.lead_author_id,
    )


def _patent_out(pat: PatentRecord) -> PatentOut:
    return PatentOut(
        id=pat.id,
        application_number=pat.application_number,
        title=pat.title,
        status=pat.status,
        filing_date=pat.filing_date,
    )


def _phd_out(s: PhdScholar) -> PhdOut:
    return PhdOut(
        id=s.id,
        registration_number=s.registration_number,
        research_topic=s.research_topic,
        stage=s.stage,
        scholar_user_id=s.scholar_user_id,
        supervisor_user_id=s.supervisor_user_id,
    )


def create_grant(
    actor: AuthActor, payload: GrantCreateIn, *, institution_id: UUID | None = None
) -> GrantOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            g = ResearchGrant.objects.create(
                institution_id=inst_id,
                grant_code=payload.grant_code.strip().upper(),
                title=payload.title.strip(),
                funding_agency=payload.funding_agency.strip(),
                principal_investigator_id=payload.principal_investigator_id,
                sanctioned_amount=Decimal(str(payload.sanctioned_amount)),
                start_date=payload.start_date,
                end_date=payload.end_date,
            )
            return _grant_out(g)
    except IntegrityError as exc:
        raise ConflictError("Grant code already exists") from exc


def list_grants(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    principal_investigator_id: UUID | None = None,
) -> list[GrantOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = ResearchGrant.objects.filter(institution_id=inst_id).order_by("-start_date")
        if status is not None:
            qs = qs.filter(status=status)
        if principal_investigator_id is not None:
            qs = qs.filter(principal_investigator_id=principal_investigator_id)
        return [_grant_out(g) for g in qs]


def utilize_grant(
    actor: AuthActor,
    grant_id: UUID,
    payload: GrantUtilizeIn,
    *,
    institution_id: UUID | None = None,
) -> GrantOut:
    inst_id = resolve_target_institution(actor, institution_id)
    amt = Decimal(str(payload.amount))
    if amt < 0:
        raise ValidationDomainError("Utilization amount cannot be negative")
    if payload.status is not None and payload.status not in ResearchGrant.Status.values:
        raise ValidationDomainError(f"Invalid grant status: {payload.status}")
    with tenant_atomic(inst_id):
        g = (
            ResearchGrant.objects.select_for_update()
            .filter(institution_id=inst_id, id=grant_id)
            .first()
        )
        if g is None:
            raise NotFoundError("Research grant not found")
        if g.utilized_amount + amt > g.sanctioned_amount:
            raise ConflictError("Grant utilization exceeds sanctioned amount")
        g.utilized_amount += amt
        if payload.status is not None:
            g.status = payload.status
        g.save(update_fields=["utilized_amount", "status", "updated_at"])
        return _grant_out(g)


def record_publication(
    actor: AuthActor, payload: PublicationCreateIn, *, institution_id: UUID | None = None
) -> PublicationOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        p = Publication.objects.create(
            institution_id=inst_id,
            title=payload.title.strip(),
            journal_or_conference=payload.journal_or_conference.strip(),
            indexing=payload.indexing.strip().upper(),
            doi=payload.doi.strip(),
            publication_year=payload.publication_year,
            lead_author_id=payload.lead_author_id,
        )
        return _pub_out(p)


def list_publications(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    lead_author_id: UUID | None = None,
    publication_year: int | None = None,
    indexing: str | None = None,
) -> list[PublicationOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = Publication.objects.filter(institution_id=inst_id).order_by("-publication_year")
        if lead_author_id is not None:
            qs = qs.filter(lead_author_id=lead_author_id)
        if publication_year is not None:
            qs = qs.filter(publication_year=publication_year)
        if indexing is not None:
            qs = qs.filter(indexing=indexing.strip().upper())
        return [_pub_out(p) for p in qs]


def record_patent(
    actor: AuthActor, payload: PatentCreateIn, *, institution_id: UUID | None = None
) -> PatentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in PatentRecord.Status.values:
        raise ValidationDomainError(f"Invalid patent status: {payload.status}")
    try:
        with tenant_atomic(inst_id):
            pat = PatentRecord.objects.create(
                institution_id=inst_id,
                application_number=payload.application_number.strip().upper(),
                title=payload.title.strip(),
                inventors=payload.inventors,
                filing_date=payload.filing_date,
                status=payload.status,
            )
            return _patent_out(pat)
    except IntegrityError as exc:
        raise ConflictError("Patent application number already exists") from exc


def list_patents(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
) -> list[PatentOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PatentRecord.objects.filter(institution_id=inst_id).order_by("-filing_date")
        if status is not None:
            qs = qs.filter(status=status)
        return [_patent_out(p) for p in qs]


def update_patent_status(
    actor: AuthActor,
    patent_id: UUID,
    payload: PatentUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> PatentOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in PatentRecord.Status.values:
        raise ValidationDomainError(f"Invalid patent status: {payload.status}")
    with tenant_atomic(inst_id):
        pat = (
            PatentRecord.objects.select_for_update()
            .filter(institution_id=inst_id, id=patent_id)
            .first()
        )
        if pat is None:
            raise NotFoundError("Patent record not found")
        pat.status = payload.status
        pat.save(update_fields=["status", "updated_at"])
        return _patent_out(pat)


def register_phd_scholar(
    actor: AuthActor, payload: PhdCreateIn, *, institution_id: UUID | None = None
) -> PhdOut:
    inst_id = resolve_target_institution(actor, institution_id)
    try:
        with tenant_atomic(inst_id):
            s = PhdScholar.objects.create(
                institution_id=inst_id,
                scholar_user_id=payload.scholar_user_id,
                supervisor_user_id=payload.supervisor_user_id,
                registration_number=payload.registration_number.strip().upper(),
                research_topic=payload.research_topic.strip(),
            )
            return _phd_out(s)
    except IntegrityError as exc:
        raise ConflictError("PhD registration number already exists") from exc


def list_phd_scholars(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    stage: str | None = None,
    supervisor_user_id: UUID | None = None,
    scholar_user_id: UUID | None = None,
) -> list[PhdOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = PhdScholar.objects.filter(institution_id=inst_id).order_by("registration_number")
        if stage is not None:
            qs = qs.filter(stage=stage)
        if supervisor_user_id is not None:
            qs = qs.filter(supervisor_user_id=supervisor_user_id)
        if scholar_user_id is not None:
            qs = qs.filter(scholar_user_id=scholar_user_id)
        return [_phd_out(s) for s in qs]


def update_phd_stage(
    actor: AuthActor,
    scholar_id: UUID,
    payload: PhdStageUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> PhdOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.stage not in PhdScholar.Stage.values:
        raise ValidationDomainError(f"Invalid PhD stage: {payload.stage}")
    with tenant_atomic(inst_id):
        s = PhdScholar.objects.filter(institution_id=inst_id, id=scholar_id).first()
        if s is None:
            raise NotFoundError("PhD scholar not found")
        s.stage = payload.stage
        s.save(update_fields=["stage", "updated_at"])
        return _phd_out(s)
