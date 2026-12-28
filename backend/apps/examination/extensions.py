from __future__ import annotations

from typing import Annotated
from uuid import UUID

import msgspec
from asgiref.sync import sync_to_async
from django_bolt.auth import AllowAny
from django_bolt.param_functions import Depends, Query

from apps.core.errors import NotFoundError, ValidationDomainError
from apps.core.rls import tenant_atomic
from apps.examination.api import exam_router
from apps.examination.models import (
    AnswerSheetBundle,
    EvaluatorAssignment,
    ExamRegistration,
    ExamSchedule,
    ExamSession,
    InvigilatorAssignment,
    QuestionPaper,
)
from apps.system.auth import AuthActor, require_permission, resolve_target_institution


class ExamRegIn(msgspec.Struct):
    exam_session_id: UUID
    student_user_id: UUID
    course_id: UUID
    exam_type: str = "REGULAR"
    fee_cleared: bool = False


class ExamRegOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    student_user_id: UUID
    course_id: UUID
    exam_type: str
    fee_cleared: bool
    status: str


class InvigilatorIn(msgspec.Struct):
    exam_schedule_id: UUID
    faculty_user_id: UUID
    room_code: str
    duty_role: str = "INVIGILATOR"


class InvigilatorOut(msgspec.Struct):
    id: UUID
    exam_schedule_id: UUID
    faculty_user_id: UUID
    room_code: str
    duty_role: str


class QuestionPaperIn(msgspec.Struct):
    exam_schedule_id: UUID
    document_id: UUID
    set_code: str = "SET-A"


class QuestionPaperOut(msgspec.Struct):
    id: UUID
    exam_schedule_id: UUID
    document_id: UUID
    set_code: str
    status: str
    uploaded_by_id: UUID | None
    approved_by_id: UUID | None


class EvaluatorIn(msgspec.Struct):
    exam_schedule_id: UUID
    faculty_user_id: UUID
    max_scripts: int = 60


class EvaluatorOut(msgspec.Struct):
    id: UUID
    exam_schedule_id: UUID
    faculty_user_id: UUID
    max_scripts: int
    assigned_scripts: int
    status: str


class AnswerBundleIn(msgspec.Struct):
    exam_schedule_id: UUID
    bundle_code: str
    anonymous_code_prefix: str = ""
    script_count: int = 0
    evaluator_user_id: UUID | None = None


class AnswerBundleOut(msgspec.Struct):
    id: UUID
    exam_schedule_id: UUID
    bundle_code: str
    anonymous_code_prefix: str
    script_count: int
    evaluator_user_id: UUID | None
    status: str


@exam_router.post("/registrations", status_code=201, guards=[AllowAny()])
async def create_exam_registration(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: ExamRegIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> ExamRegOut:
    def _run() -> ExamRegOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            if not ExamSession.objects.filter(
                institution_id=inst_id, id=payload.exam_session_id
            ).exists():
                raise NotFoundError("Exam session not found")
            status = (
                ExamRegistration.Status.APPROVED
                if payload.fee_cleared
                else ExamRegistration.Status.FEE_PENDING
            )
            reg = ExamRegistration.objects.create(
                institution_id=inst_id,
                exam_session_id=payload.exam_session_id,
                student_user_id=payload.student_user_id,
                course_id=payload.course_id,
                exam_type=payload.exam_type,
                fee_cleared=payload.fee_cleared,
                status=status,
            )
            return ExamRegOut(
                id=reg.id,
                exam_session_id=reg.exam_session_id,
                student_user_id=reg.student_user_id,
                course_id=reg.course_id,
                exam_type=reg.exam_type,
                fee_cleared=reg.fee_cleared,
                status=reg.status,
            )

    return await sync_to_async(_run)()


@exam_router.get("/registrations", guards=[AllowAny()])
async def list_exam_registrations(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_session_id: Annotated[UUID | None, Query()] = None,
) -> list[ExamRegOut]:
    def _run() -> list[ExamRegOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            qs = ExamRegistration.objects.filter(institution_id=inst_id)
            if exam_session_id is not None:
                qs = qs.filter(exam_session_id=exam_session_id)
            return [
                ExamRegOut(
                    id=r.id,
                    exam_session_id=r.exam_session_id,
                    student_user_id=r.student_user_id,
                    course_id=r.course_id,
                    exam_type=r.exam_type,
                    fee_cleared=r.fee_cleared,
                    status=r.status,
                )
                for r in qs
            ]

    return await sync_to_async(_run)()


@exam_router.post("/invigilators", status_code=201, guards=[AllowAny()])
async def assign_invigilator(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: InvigilatorIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> InvigilatorOut:
    def _run() -> InvigilatorOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            if not ExamSchedule.objects.filter(
                institution_id=inst_id, id=payload.exam_schedule_id
            ).exists():
                raise NotFoundError("Exam schedule not found")
            inv = InvigilatorAssignment.objects.create(
                institution_id=inst_id,
                exam_schedule_id=payload.exam_schedule_id,
                faculty_user_id=payload.faculty_user_id,
                room_code=payload.room_code.strip(),
                duty_role=payload.duty_role.strip(),
            )
            return InvigilatorOut(
                id=inv.id,
                exam_schedule_id=inv.exam_schedule_id,
                faculty_user_id=inv.faculty_user_id,
                room_code=inv.room_code,
                duty_role=inv.duty_role,
            )

    return await sync_to_async(_run)()


@exam_router.get("/invigilators", guards=[AllowAny()])
async def list_invigilators(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
    exam_schedule_id: Annotated[UUID | None, Query()] = None,
) -> list[InvigilatorOut]:
    def _run() -> list[InvigilatorOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            qs = InvigilatorAssignment.objects.filter(institution_id=inst_id)
            if exam_schedule_id is not None:
                qs = qs.filter(exam_schedule_id=exam_schedule_id)
            return [
                InvigilatorOut(
                    id=i.id,
                    exam_schedule_id=i.exam_schedule_id,
                    faculty_user_id=i.faculty_user_id,
                    room_code=i.room_code,
                    duty_role=i.duty_role,
                )
                for i in qs
            ]

    return await sync_to_async(_run)()


@exam_router.post("/question-papers", status_code=201, guards=[AllowAny()])
async def create_question_paper(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: QuestionPaperIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> QuestionPaperOut:
    def _run() -> QuestionPaperOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            qp = QuestionPaper.objects.create(
                institution_id=inst_id,
                exam_schedule_id=payload.exam_schedule_id,
                document_id=payload.document_id,
                set_code=payload.set_code.strip().upper(),
                uploaded_by_id=actor.user_id,
            )
            return QuestionPaperOut(
                id=qp.id,
                exam_schedule_id=qp.exam_schedule_id,
                document_id=qp.document_id,
                set_code=qp.set_code,
                status=qp.status,
                uploaded_by_id=qp.uploaded_by_id,
                approved_by_id=qp.approved_by_id,
            )

    return await sync_to_async(_run)()


@exam_router.post("/question-papers/{qp_id}/status", guards=[AllowAny()])
async def update_question_paper_status(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    qp_id: UUID,
    status: Annotated[str, Query()],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> QuestionPaperOut:
    def _run() -> QuestionPaperOut:
        inst_id = resolve_target_institution(actor, institution_id)
        if status not in QuestionPaper.Status.values:
            raise ValidationDomainError(f"Invalid status: {status}")
        with tenant_atomic(inst_id):
            qp = QuestionPaper.objects.select_for_update().filter(
                institution_id=inst_id, id=qp_id
            ).first()
            if qp is None:
                raise NotFoundError("Question paper not found")
            qp.status = status
            if status in {QuestionPaper.Status.APPROVED, QuestionPaper.Status.SEALED}:
                qp.approved_by_id = actor.user_id
            qp.save(update_fields=["status", "approved_by_id", "updated_at"])
            return QuestionPaperOut(
                id=qp.id,
                exam_schedule_id=qp.exam_schedule_id,
                document_id=qp.document_id,
                set_code=qp.set_code,
                status=qp.status,
                uploaded_by_id=qp.uploaded_by_id,
                approved_by_id=qp.approved_by_id,
            )

    return await sync_to_async(_run)()


@exam_router.get("/question-papers", guards=[AllowAny()])
async def list_question_papers(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[QuestionPaperOut]:
    def _run() -> list[QuestionPaperOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                QuestionPaperOut(
                    id=q.id,
                    exam_schedule_id=q.exam_schedule_id,
                    document_id=q.document_id,
                    set_code=q.set_code,
                    status=q.status,
                    uploaded_by_id=q.uploaded_by_id,
                    approved_by_id=q.approved_by_id,
                )
                for q in QuestionPaper.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@exam_router.post("/evaluators", status_code=201, guards=[AllowAny()])
async def assign_evaluator(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: EvaluatorIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> EvaluatorOut:
    def _run() -> EvaluatorOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            ev = EvaluatorAssignment.objects.create(
                institution_id=inst_id,
                exam_schedule_id=payload.exam_schedule_id,
                faculty_user_id=payload.faculty_user_id,
                max_scripts=payload.max_scripts,
            )
            return EvaluatorOut(
                id=ev.id,
                exam_schedule_id=ev.exam_schedule_id,
                faculty_user_id=ev.faculty_user_id,
                max_scripts=ev.max_scripts,
                assigned_scripts=ev.assigned_scripts,
                status=ev.status,
            )

    return await sync_to_async(_run)()


@exam_router.get("/evaluators", guards=[AllowAny()])
async def list_evaluators(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[EvaluatorOut]:
    def _run() -> list[EvaluatorOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                EvaluatorOut(
                    id=e.id,
                    exam_schedule_id=e.exam_schedule_id,
                    faculty_user_id=e.faculty_user_id,
                    max_scripts=e.max_scripts,
                    assigned_scripts=e.assigned_scripts,
                    status=e.status,
                )
                for e in EvaluatorAssignment.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()


@exam_router.post("/answer-bundles", status_code=201, guards=[AllowAny()])
async def create_answer_bundle(
    actor: Annotated[AuthActor, Depends(require_permission("exam.manage"))],
    payload: AnswerBundleIn,
    institution_id: Annotated[UUID | None, Query()] = None,
) -> AnswerBundleOut:
    def _run() -> AnswerBundleOut:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            status = (
                AnswerSheetBundle.Status.ASSIGNED
                if payload.evaluator_user_id
                else AnswerSheetBundle.Status.COLLECTED
            )
            b = AnswerSheetBundle.objects.create(
                institution_id=inst_id,
                exam_schedule_id=payload.exam_schedule_id,
                bundle_code=payload.bundle_code.strip(),
                anonymous_code_prefix=payload.anonymous_code_prefix.strip(),
                script_count=payload.script_count,
                evaluator_user_id=payload.evaluator_user_id,
                status=status,
            )
            return AnswerBundleOut(
                id=b.id,
                exam_schedule_id=b.exam_schedule_id,
                bundle_code=b.bundle_code,
                anonymous_code_prefix=b.anonymous_code_prefix,
                script_count=b.script_count,
                evaluator_user_id=b.evaluator_user_id,
                status=b.status,
            )

    return await sync_to_async(_run)()


@exam_router.get("/answer-bundles", guards=[AllowAny()])
async def list_answer_bundles(
    actor: Annotated[AuthActor, Depends(require_permission("exam.view"))],
    institution_id: Annotated[UUID | None, Query()] = None,
) -> list[AnswerBundleOut]:
    def _run() -> list[AnswerBundleOut]:
        inst_id = resolve_target_institution(actor, institution_id)
        with tenant_atomic(inst_id):
            return [
                AnswerBundleOut(
                    id=b.id,
                    exam_schedule_id=b.exam_schedule_id,
                    bundle_code=b.bundle_code,
                    anonymous_code_prefix=b.anonymous_code_prefix,
                    script_count=b.script_count,
                    evaluator_user_id=b.evaluator_user_id,
                    status=b.status,
                )
                for b in AnswerSheetBundle.objects.filter(institution_id=inst_id)
            ]

    return await sync_to_async(_run)()
