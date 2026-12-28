from __future__ import annotations

import uuid
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError

from apps.accreditation.models import (
    AccreditationCycle,
    AccreditationMetric,
    EvidenceItem,
    IqacAuditReport,
)
from apps.accreditation.schemas import (
    AccredCycleCreateIn,
    AccredCycleOut,
    AccredCycleSummaryOut,
    AccredCycleUpdateIn,
    AuditReportGenerateIn,
    AuditReportOut,
    EvidenceLinkIn,
    EvidenceOut,
    MetricCreateIn,
    MetricOut,
)
from apps.admission.models import StudentRecord
from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.graduation.models import DegreeCertificate
from apps.hr.models import Employee
from apps.research.models import PatentRecord, Publication
from apps.system.auth import AuthActor, resolve_target_institution


def _cycle_out(c: AccreditationCycle) -> AccredCycleOut:
    return AccredCycleOut(
        id=c.id,
        framework=c.framework,
        code=c.code,
        title=c.title,
        academic_year_code=c.academic_year_code,
        status=c.status,
    )


def _metric_out(m: AccreditationMetric) -> MetricOut:
    return MetricOut(
        id=m.id,
        cycle_id=m.cycle_id,
        criterion_code=m.criterion_code,
        title=m.title,
        target_value=float(m.target_value),
        achieved_value=float(m.achieved_value),
    )


def _evidence_out(ev: EvidenceItem) -> EvidenceOut:
    return EvidenceOut(
        id=ev.id,
        metric_id=ev.metric_id,
        document_id=ev.document_id,
        title=ev.title,
        verified=ev.verified,
    )


def _report_out(rep: IqacAuditReport) -> AuditReportOut:
    return AuditReportOut(
        id=rep.id,
        cycle_id=rep.cycle_id,
        report_number=rep.report_number,
        overall_score=float(rep.overall_score),
        summary=rep.summary,
        generated_at=rep.generated_at,
    )


def create_cycle(
    actor: AuthActor, payload: AccredCycleCreateIn, *, institution_id: UUID | None = None
) -> AccredCycleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.framework not in AccreditationCycle.Framework.values:
        raise ValidationDomainError(f"Invalid framework: {payload.framework}")
    try:
        with tenant_atomic(inst_id):
            c = AccreditationCycle.objects.create(
                institution_id=inst_id,
                framework=payload.framework,
                code=payload.code.strip().upper(),
                title=payload.title.strip(),
                academic_year_code=payload.academic_year_code,
            )
            return _cycle_out(c)
    except IntegrityError as exc:
        raise ConflictError("Accreditation cycle code already exists") from exc


def list_cycles(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    framework: str | None = None,
    status: str | None = None,
) -> list[AccredCycleOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AccreditationCycle.objects.filter(institution_id=inst_id).order_by("-created_at")
        if framework is not None:
            qs = qs.filter(framework=framework)
        if status is not None:
            qs = qs.filter(status=status)
        return [_cycle_out(c) for c in qs]


def update_cycle(
    actor: AuthActor,
    cycle_id: UUID,
    payload: AccredCycleUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> AccredCycleOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in AccreditationCycle.Status.values:
        raise ValidationDomainError(f"Invalid cycle status: {payload.status}")
    with tenant_atomic(inst_id):
        c = (
            AccreditationCycle.objects.select_for_update()
            .filter(institution_id=inst_id, id=cycle_id)
            .first()
        )
        if c is None:
            raise NotFoundError("Accreditation cycle not found")
        c.status = payload.status
        if payload.title is not None:
            c.title = payload.title.strip()
        c.save(update_fields=["status", "title", "updated_at"])
        return _cycle_out(c)


def get_cycle_summary(
    actor: AuthActor, cycle_id: UUID, *, institution_id: UUID | None = None
) -> AccredCycleSummaryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        cyc = AccreditationCycle.objects.filter(institution_id=inst_id, id=cycle_id).first()
        if cyc is None:
            raise NotFoundError("Accreditation cycle not found")
        metrics_count = AccreditationMetric.objects.filter(
            institution_id=inst_id, cycle=cyc
        ).count()
        evidence_count = EvidenceItem.objects.filter(
            institution_id=inst_id, metric__cycle=cyc
        ).count()
        return AccredCycleSummaryOut(
            cycle_id=cyc.id,
            code=cyc.code,
            metrics_count=metrics_count,
            evidence_count=evidence_count,
            active_students=StudentRecord.objects.filter(
                institution_id=inst_id, status=StudentRecord.Status.ACTIVE
            ).count(),
            active_employees=Employee.objects.filter(
                institution_id=inst_id, status=Employee.Status.ACTIVE
            ).count(),
            publications_count=Publication.objects.filter(institution_id=inst_id).count(),
            patents_count=PatentRecord.objects.filter(institution_id=inst_id).count(),
            certificates_issued=DegreeCertificate.objects.filter(
                institution_id=inst_id, revoked=False
            ).count(),
        )


def add_metric(
    actor: AuthActor, payload: MetricCreateIn, *, institution_id: UUID | None = None
) -> MetricOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not AccreditationCycle.objects.filter(
            institution_id=inst_id, id=payload.cycle_id
        ).exists():
            raise NotFoundError("Accreditation cycle not found")
        m = AccreditationMetric.objects.create(
            institution_id=inst_id,
            cycle_id=payload.cycle_id,
            criterion_code=payload.criterion_code.strip().upper(),
            title=payload.title.strip(),
            target_value=Decimal(str(payload.target_value)),
            achieved_value=Decimal(str(payload.achieved_value)),
            narrative=payload.narrative,
        )
        return _metric_out(m)


def list_metrics(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    cycle_id: UUID | None = None,
) -> list[MetricOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AccreditationMetric.objects.filter(institution_id=inst_id).order_by("criterion_code")
        if cycle_id is not None:
            qs = qs.filter(cycle_id=cycle_id)
        return [_metric_out(m) for m in qs]


def link_evidence(
    actor: AuthActor, payload: EvidenceLinkIn, *, institution_id: UUID | None = None
) -> EvidenceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        if not AccreditationMetric.objects.filter(
            institution_id=inst_id, id=payload.metric_id
        ).exists():
            raise NotFoundError("Accreditation metric not found")
        ev = EvidenceItem.objects.create(
            institution_id=inst_id,
            metric_id=payload.metric_id,
            document_id=payload.document_id,
            title=payload.title.strip(),
            verified=payload.verified,
        )
        return _evidence_out(ev)


def list_evidence(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    metric_id: UUID | None = None,
    verified: bool | None = None,
) -> list[EvidenceOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = EvidenceItem.objects.filter(institution_id=inst_id).order_by("-created_at")
        if metric_id is not None:
            qs = qs.filter(metric_id=metric_id)
        if verified is not None:
            qs = qs.filter(verified=verified)
        return [_evidence_out(e) for e in qs]


def generate_iqac_report(
    actor: AuthActor, payload: AuditReportGenerateIn, *, institution_id: UUID | None = None
) -> AuditReportOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        cyc = AccreditationCycle.objects.filter(institution_id=inst_id, id=payload.cycle_id).first()
        if cyc is None:
            raise NotFoundError("Accreditation cycle not found")
        metrics = list(AccreditationMetric.objects.filter(institution_id=inst_id, cycle=cyc))
        if metrics:
            ratios = [
                min(Decimal("1"), m.achieved_value / m.target_value) * Decimal("100")
                for m in metrics
                if m.target_value > 0
            ]
            score = (
                (sum(ratios, Decimal("0")) / Decimal(len(ratios))).quantize(Decimal("0.01"))
                if ratios
                else Decimal("0.00")
            )
        else:
            score = Decimal("0.00")

        rep = IqacAuditReport.objects.create(
            institution_id=inst_id,
            cycle=cyc,
            report_number=f"IQAC-{uuid.uuid4().hex[:8].upper()}",
            summary=payload.summary or f"Automated IQAC summary across {len(metrics)} metrics",
            overall_score=score,
        )
        return _report_out(rep)


def list_iqac_reports(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    cycle_id: UUID | None = None,
) -> list[AuditReportOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = IqacAuditReport.objects.filter(institution_id=inst_id).order_by("-generated_at")
        if cycle_id is not None:
            qs = qs.filter(cycle_id=cycle_id)
        return [_report_out(r) for r in qs]
