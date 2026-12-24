from __future__ import annotations

import uuid
from decimal import Decimal
from uuid import UUID

from django.db import IntegrityError
from django.utils import timezone

from apps.core.errors import ConflictError, NotFoundError, ValidationDomainError
from apps.core.outbox import enqueue_outbox_event
from apps.core.rls import tenant_atomic
from apps.student_dev.models import (
    AntiRaggingIncident,
    CounsellingSession,
    DisciplinaryAction,
    GrievanceTicket,
    MentoringLog,
    StudentSurvey,
    SurveyResponse,
    WelfareApplication,
)
from apps.student_dev.schemas import (
    AntiRaggingCreateIn,
    AntiRaggingOut,
    AntiRaggingUpdateIn,
    CounsellingCreateIn,
    CounsellingOut,
    CounsellingUpdateIn,
    DisciplinaryCreateIn,
    DisciplinaryOut,
    GrievanceCreateIn,
    GrievanceOut,
    GrievanceResolveIn,
    MentoringCreateIn,
    MentoringOut,
    SurveyAnalyticsOut,
    SurveyCreateIn,
    SurveyOut,
    SurveyRespondIn,
    SurveyResponseOut,
    WelfareCreateIn,
    WelfareOut,
)
from apps.system.auth import AuthActor, assert_self_or_manage, resolve_target_institution


def _counselling_out(s: CounsellingSession, *, include_notes: bool = True) -> CounsellingOut:
    return CounsellingOut(
        id=s.id,
        student_user_id=s.student_user_id,
        counsellor_user_id=s.counsellor_user_id,
        scheduled_at=s.scheduled_at,
        topic=s.topic,
        status=s.status,
        confidential_notes=s.confidential_notes if include_notes else "",
    )


def _mentoring_out(m: MentoringLog) -> MentoringOut:
    return MentoringOut(
        id=m.id,
        mentor_user_id=m.mentor_user_id,
        student_user_id=m.student_user_id,
        meeting_date=m.meeting_date,
        summary=m.summary,
        action_items=m.action_items,
    )


def _grievance_out(g: GrievanceTicket) -> GrievanceOut:
    return GrievanceOut(
        id=g.id,
        ticket_number=g.ticket_number,
        category=g.category,
        subject=g.subject,
        status=g.status,
        resolution_notes=g.resolution_notes,
    )


def _anti_ragging_out(inc: AntiRaggingIncident) -> AntiRaggingOut:
    return AntiRaggingOut(
        id=inc.id,
        incident_number=inc.incident_number,
        location=inc.location,
        severity=inc.severity,
        status=inc.status,
        committee_action=inc.committee_action,
    )


def _welfare_out(w: WelfareApplication) -> WelfareOut:
    return WelfareOut(
        id=w.id,
        student_user_id=w.student_user_id,
        scheme_name=w.scheme_name,
        amount_requested=float(w.amount_requested),
        status=w.status,
    )


def create_counselling_session(
    actor: AuthActor, payload: CounsellingCreateIn, *, institution_id: UUID | None = None
) -> CounsellingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        s = CounsellingSession.objects.create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            counsellor_user_id=payload.counsellor_user_id,
            scheduled_at=payload.scheduled_at,
            topic=payload.topic.strip(),
        )
        return _counselling_out(s)


def list_counselling_sessions(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    counsellor_user_id: UUID | None = None,
    status: str | None = None,
) -> list[CounsellingOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    can_view_notes = actor.is_platform_admin or "student_dev.manage" in actor.permissions
    with tenant_atomic(inst_id):
        qs = CounsellingSession.objects.filter(institution_id=inst_id).order_by("-scheduled_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if counsellor_user_id is not None:
            qs = qs.filter(counsellor_user_id=counsellor_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_counselling_out(s, include_notes=can_view_notes) for s in qs]


def update_counselling_session(
    actor: AuthActor,
    session_id: UUID,
    payload: CounsellingUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> CounsellingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status is not None and payload.status not in CounsellingSession.Status.values:
        raise ValidationDomainError(f"Invalid counselling status: {payload.status}")
    with tenant_atomic(inst_id):
        s = (
            CounsellingSession.objects.select_for_update()
            .filter(institution_id=inst_id, id=session_id)
            .first()
        )
        if s is None:
            raise NotFoundError("Counselling session not found")
        if payload.status is not None:
            s.status = payload.status
        if payload.confidential_notes is not None:
            s.confidential_notes = payload.confidential_notes
        s.save(update_fields=["status", "confidential_notes", "updated_at"])
        return _counselling_out(s)


def log_mentoring(
    actor: AuthActor, payload: MentoringCreateIn, *, institution_id: UUID | None = None
) -> MentoringOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        m = MentoringLog.objects.create(
            institution_id=inst_id,
            mentor_user_id=payload.mentor_user_id,
            student_user_id=payload.student_user_id,
            meeting_date=payload.meeting_date,
            summary=payload.summary,
            action_items=payload.action_items,
        )
        return _mentoring_out(m)


def list_mentoring_logs(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    mentor_user_id: UUID | None = None,
    student_user_id: UUID | None = None,
) -> list[MentoringOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = MentoringLog.objects.filter(institution_id=inst_id).order_by("-meeting_date")
        if mentor_user_id is not None:
            qs = qs.filter(mentor_user_id=mentor_user_id)
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        return [_mentoring_out(m) for m in qs]


def submit_grievance(
    actor: AuthActor, payload: GrievanceCreateIn, *, institution_id: UUID | None = None
) -> GrievanceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        g = GrievanceTicket.objects.create(
            institution_id=inst_id,
            ticket_number=f"GRV-{uuid.uuid4().hex[:8].upper()}",
            submitted_by_user_id=None if payload.is_anonymous else actor.user_id,
            category=payload.category.strip().upper(),
            subject=payload.subject.strip(),
            description=payload.description,
            is_anonymous=payload.is_anonymous,
        )
        return _grievance_out(g)


def list_grievances(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    category: str | None = None,
    status: str | None = None,
) -> list[GrievanceOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = GrievanceTicket.objects.filter(institution_id=inst_id).order_by("-created_at")
        if category is not None:
            qs = qs.filter(category=category.strip().upper())
        if status is not None:
            qs = qs.filter(status=status)
        return [_grievance_out(g) for g in qs]


def resolve_grievance(
    actor: AuthActor,
    grievance_id: UUID,
    payload: GrievanceResolveIn,
    *,
    institution_id: UUID | None = None,
) -> GrievanceOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in GrievanceTicket.Status.values:
        raise ValidationDomainError(f"Invalid grievance status: {payload.status}")
    with tenant_atomic(inst_id):
        g = GrievanceTicket.objects.filter(institution_id=inst_id, id=grievance_id).first()
        if g is None:
            raise NotFoundError("Grievance ticket not found")
        g.status = payload.status
        g.resolution_notes = payload.resolution_notes
        if payload.status in (GrievanceTicket.Status.RESOLVED, GrievanceTicket.Status.CLOSED):
            g.resolved_at = timezone.now()
        g.save()
        return _grievance_out(g)


def report_anti_ragging(
    actor: AuthActor, payload: AntiRaggingCreateIn, *, institution_id: UUID | None = None
) -> AntiRaggingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        inc = AntiRaggingIncident.objects.create(
            institution_id=inst_id,
            incident_number=f"ARG-{uuid.uuid4().hex[:8].upper()}",
            reported_by_user_id=actor.user_id,
            location=payload.location.strip(),
            incident_date=payload.incident_date,
            description=payload.description,
            severity=payload.severity.upper(),
        )
        enqueue_outbox_event(
            institution_id=inst_id,
            event_type="student_dev.anti_ragging.reported",
            aggregate_type="AntiRaggingIncident",
            aggregate_id=inc.id,
            payload={"incident_number": inc.incident_number, "severity": inc.severity},
        )
        return _anti_ragging_out(inc)


def list_anti_ragging(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    status: str | None = None,
    severity: str | None = None,
) -> list[AntiRaggingOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = AntiRaggingIncident.objects.filter(institution_id=inst_id).order_by("-incident_date")
        if status is not None:
            qs = qs.filter(status=status)
        if severity is not None:
            qs = qs.filter(severity=severity.upper())
        return [_anti_ragging_out(inc) for inc in qs]


def update_anti_ragging(
    actor: AuthActor,
    incident_id: UUID,
    payload: AntiRaggingUpdateIn,
    *,
    institution_id: UUID | None = None,
) -> AntiRaggingOut:
    inst_id = resolve_target_institution(actor, institution_id)
    if payload.status not in AntiRaggingIncident.Status.values:
        raise ValidationDomainError(f"Invalid anti-ragging status: {payload.status}")
    with tenant_atomic(inst_id):
        inc = (
            AntiRaggingIncident.objects.select_for_update()
            .filter(institution_id=inst_id, id=incident_id)
            .first()
        )
        if inc is None:
            raise NotFoundError("Anti-ragging incident not found")
        inc.status = payload.status
        if payload.committee_action:
            inc.committee_action = payload.committee_action
        inc.save(update_fields=["status", "committee_action", "updated_at"])
        return _anti_ragging_out(inc)


def issue_disciplinary_action(
    actor: AuthActor, payload: DisciplinaryCreateIn, *, institution_id: UUID | None = None
) -> DisciplinaryOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        da = DisciplinaryAction.objects.create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            incident_summary=payload.incident_summary,
            action_taken=payload.action_taken,
            penalty_type=payload.penalty_type.upper(),
            issued_by_id=actor.user_id,
        )
        return DisciplinaryOut(
            id=da.id,
            student_user_id=da.student_user_id,
            action_taken=da.action_taken,
            penalty_type=da.penalty_type,
            issued_at=da.issued_at,
        )


def list_disciplinary_actions(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    penalty_type: str | None = None,
) -> list[DisciplinaryOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = DisciplinaryAction.objects.filter(institution_id=inst_id).order_by("-issued_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if penalty_type is not None:
            qs = qs.filter(penalty_type=penalty_type.upper())
        return [
            DisciplinaryOut(
                id=da.id,
                student_user_id=da.student_user_id,
                action_taken=da.action_taken,
                penalty_type=da.penalty_type,
                issued_at=da.issued_at,
            )
            for da in qs
        ]


def create_survey(
    actor: AuthActor, payload: SurveyCreateIn, *, institution_id: UUID | None = None
) -> SurveyOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        s = StudentSurvey.objects.create(
            institution_id=inst_id,
            title=payload.title.strip(),
            questions=payload.questions,
        )
        return SurveyOut(id=s.id, title=s.title, questions=list(s.questions), is_active=s.is_active)


def list_surveys(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    is_active: bool | None = None,
) -> list[SurveyOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = StudentSurvey.objects.filter(institution_id=inst_id).order_by("-created_at")
        if is_active is not None:
            qs = qs.filter(is_active=is_active)
        return [
            SurveyOut(id=s.id, title=s.title, questions=list(s.questions), is_active=s.is_active)
            for s in qs
        ]


def respond_survey(
    actor: AuthActor,
    survey_id: UUID,
    payload: SurveyRespondIn,
    *,
    institution_id: UUID | None = None,
) -> SurveyResponseOut:
    inst_id = resolve_target_institution(actor, institution_id)
    resp_uid = payload.respondent_user_id or actor.user_id
    if resp_uid is None:
        raise ValidationDomainError("respondent_user_id is required")
    assert_self_or_manage(actor, resp_uid, "student_dev.manage", label="survey response")
    try:
        with tenant_atomic(inst_id):
            if not StudentSurvey.objects.filter(
                institution_id=inst_id, id=survey_id, is_active=True
            ).exists():
                raise NotFoundError("Active survey not found")
            r = SurveyResponse.objects.create(
                institution_id=inst_id,
                survey_id=survey_id,
                respondent_user_id=resp_uid,
                answers=payload.answers,
            )
            return SurveyResponseOut(
                id=r.id, survey_id=r.survey_id, respondent_user_id=r.respondent_user_id
            )
    except IntegrityError as exc:
        raise ConflictError("User has already submitted a response to this survey") from exc


def get_survey_analytics(
    actor: AuthActor, survey_id: UUID, *, institution_id: UUID | None = None
) -> SurveyAnalyticsOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        survey = StudentSurvey.objects.filter(institution_id=inst_id, id=survey_id).first()
        if survey is None:
            raise NotFoundError("Survey not found")
        responses = list(SurveyResponse.objects.filter(institution_id=inst_id, survey=survey))
        totals: dict[str, list[float]] = {}
        for resp in responses:
            for key, val in resp.answers.items():
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    totals.setdefault(str(key), []).append(float(val))
        averages = {k: round(sum(vals) / len(vals), 2) for k, vals in totals.items()}
        return SurveyAnalyticsOut(
            survey_id=survey.id,
            title=survey.title,
            total_responses=len(responses),
            numeric_averages=averages,
        )


def apply_welfare(
    actor: AuthActor, payload: WelfareCreateIn, *, institution_id: UUID | None = None
) -> WelfareOut:
    inst_id = resolve_target_institution(actor, institution_id)
    assert_self_or_manage(
        actor, payload.student_user_id, "student_dev.manage", label="welfare application"
    )
    with tenant_atomic(inst_id):
        w = WelfareApplication.objects.create(
            institution_id=inst_id,
            student_user_id=payload.student_user_id,
            scheme_name=payload.scheme_name.strip(),
            amount_requested=Decimal(str(payload.amount_requested)),
        )
        return _welfare_out(w)


def list_welfare(
    actor: AuthActor,
    *,
    institution_id: UUID | None = None,
    student_user_id: UUID | None = None,
    status: str | None = None,
) -> list[WelfareOut]:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        qs = WelfareApplication.objects.filter(institution_id=inst_id).order_by("-created_at")
        if student_user_id is not None:
            qs = qs.filter(student_user_id=student_user_id)
        if status is not None:
            qs = qs.filter(status=status)
        return [_welfare_out(w) for w in qs]


def approve_welfare(
    actor: AuthActor, welfare_id: UUID, *, institution_id: UUID | None = None
) -> WelfareOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        w = WelfareApplication.objects.filter(institution_id=inst_id, id=welfare_id).first()
        if w is None:
            raise NotFoundError("Welfare application not found")
        w.status = WelfareApplication.Status.APPROVED
        w.save(update_fields=["status", "updated_at"])
        return _welfare_out(w)


def disburse_welfare(
    actor: AuthActor, welfare_id: UUID, *, institution_id: UUID | None = None
) -> WelfareOut:
    inst_id = resolve_target_institution(actor, institution_id)
    with tenant_atomic(inst_id):
        w = (
            WelfareApplication.objects.select_for_update()
            .filter(institution_id=inst_id, id=welfare_id)
            .first()
        )
        if w is None:
            raise NotFoundError("Welfare application not found")
        if w.status != WelfareApplication.Status.APPROVED:
            raise ConflictError("Welfare application must be APPROVED before disbursement")
        w.status = WelfareApplication.Status.DISBURSED
        w.save(update_fields=["status", "updated_at"])
        return _welfare_out(w)
