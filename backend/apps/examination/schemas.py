from __future__ import annotations

from datetime import date, datetime, time
from typing import Any
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


class ExamSessionCreateIn(msgspec.Struct):
    semester_id: UUID
    code: str
    name: str
    start_date: date
    end_date: date
    exam_type: str = "REGULAR"


class ExamSessionUpdateIn(msgspec.Struct):
    name: str | None = None
    start_date: date | None = None
    end_date: date | None = None


class ExamSessionOut(msgspec.Struct):
    id: UUID
    semester_id: UUID
    code: str
    name: str
    exam_type: str
    start_date: date
    end_date: date
    results_published: bool
    published_at: datetime | None = None


class ExamSessionListOut(msgspec.Struct):
    items: list[ExamSessionOut]
    meta: PageMeta


class ExamScheduleCreateIn(msgspec.Struct):
    exam_session_id: UUID
    course_id: UUID
    exam_date: date
    start_time: time
    end_time: time
    max_marks: float = 100.0


class ExamScheduleOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    course_id: UUID
    exam_date: date
    start_time: time
    end_time: time
    max_marks: float


class EligibilityCheckIn(msgspec.Struct):
    exam_session_id: UUID
    student_user_id: UUID
    course_id: UUID
    attendance_percent: float
    fee_cleared: bool = True
    min_attendance_percent: float = 75.0
    override_reason: str = ""


class EligibilityOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    student_user_id: UUID
    course_id: UUID
    attendance_percent: float
    fee_cleared: bool
    is_eligible: bool
    override_reason: str = ""


class HallTicketIssueIn(msgspec.Struct):
    exam_session_id: UUID
    student_user_id: UUID
    room_code: str = "HALL-A"
    seat_number: str = "A-01"


class RoomCapacityIn(msgspec.Struct):
    room_code: str
    capacity: int


class SeatingPlanIn(msgspec.Struct):
    rooms: list[RoomCapacityIn]


class HallTicketOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    student_user_id: UUID
    ticket_number: str
    room_code: str
    seat_number: str
    issued_at: datetime | None = None


class MarksEntryIn(msgspec.Struct):
    exam_session_id: UUID
    course_id: UUID
    student_user_id: UUID
    internal_marks: float
    external_marks: float
    credits: float = 4.0


class MarksModerationIn(msgspec.Struct):
    exam_session_id: UUID
    course_id: UUID
    grace_marks: float


class MarksEntryOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    course_id: UUID
    student_user_id: UUID
    internal_marks: float
    external_marks: float
    total_marks: float
    credits: float
    grade: str
    grade_point: float
    passed: bool
    moderated: bool
    locked: bool


class SemesterResultOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    student_user_id: UUID
    total_credits: float
    earned_credits: float
    sgpa: float
    cgpa: float
    result_status: str
    published_at: datetime | None = None


class ResultStatusUpdateIn(msgspec.Struct):
    withhold: bool


class RevaluationCreateIn(msgspec.Struct):
    marks_entry_id: UUID
    reason: str


class RevaluationResolveIn(msgspec.Struct):
    status: str
    revised_external_marks: float | None = None
    evaluator_remarks: str = ""


class RevaluationOut(msgspec.Struct):
    id: UUID
    exam_session_id: UUID
    marks_entry_id: UUID
    student_user_id: UUID
    reason: str
    status: str
    revised_external_marks: float | None = None
    evaluator_remarks: str = ""
    resolved_at: datetime | None = None


class TranscriptOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    transcript_number: str
    verification_hash: str
    cgpa: float
    total_credits_earned: float
    semesters_summary: list[dict[str, Any]]
    issued_at: datetime


class TranscriptVerifyOut(msgspec.Struct):
    valid: bool
    transcript_number: str
    student_user_id: UUID
    cgpa: float
    issued_at: datetime
