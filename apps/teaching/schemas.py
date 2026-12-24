from __future__ import annotations

from datetime import date, datetime, time
from typing import Any
from uuid import UUID

import msgspec


class ClassroomCreateIn(msgspec.Struct):
    code: str
    name: str
    campus_id: UUID | None = None
    building: str = ""
    capacity: int = 60
    room_type: str = "LECTURE"


class ClassroomUpdateIn(msgspec.Struct):
    name: str | None = None
    building: str | None = None
    capacity: int | None = None
    room_type: str | None = None
    is_active: bool | None = None


class ClassroomOut(msgspec.Struct):
    id: UUID
    campus_id: UUID | None
    code: str
    name: str
    building: str
    capacity: int
    room_type: str
    is_active: bool


class TimetableSlotCreateIn(msgspec.Struct):
    course_offering_id: UUID
    day_of_week: int
    start_time: time
    end_time: time
    classroom_id: UUID | None = None
    faculty_user_id: UUID | None = None


class TimetableSlotOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    classroom_id: UUID | None
    day_of_week: int
    start_time: time
    end_time: time
    faculty_user_id: UUID | None


class ClassSessionCreateIn(msgspec.Struct):
    course_offering_id: UUID
    session_date: date
    topic: str
    timetable_slot_id: UUID | None = None


class ClassSessionOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    timetable_slot_id: UUID | None
    session_date: date
    topic: str


class AttendanceMarkItemIn(msgspec.Struct):
    student_user_id: UUID
    status: str = "PRESENT"


class AttendanceMarkBatchIn(msgspec.Struct):
    entries: list[AttendanceMarkItemIn]


class AttendanceRecordOut(msgspec.Struct):
    id: UUID
    class_session_id: UUID
    student_user_id: UUID
    status: str


class AttendancePercentOut(msgspec.Struct):
    student_user_id: UUID
    course_offering_id: UUID
    total_sessions: int
    present_count: int
    percentage: float


class MaterialCreateIn(msgspec.Struct):
    course_offering_id: UUID
    title: str
    description: str = ""
    document_id: UUID | None = None
    external_url: str = ""


class MaterialOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    title: str
    description: str
    document_id: UUID | None
    external_url: str


class AssignmentCreateIn(msgspec.Struct):
    course_offering_id: UUID
    title: str
    due_at: datetime
    instructions: str = ""
    max_marks: float = 100.0


class AssignmentUpdateIn(msgspec.Struct):
    title: str | None = None
    instructions: str | None = None
    due_at: datetime | None = None
    max_marks: float | None = None


class AssignmentOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    title: str
    instructions: str
    due_at: datetime
    max_marks: float


class SubmissionIn(msgspec.Struct):
    student_user_id: UUID | None = None
    document_id: UUID | None = None
    submission_text: str = ""


class GradeSubmissionIn(msgspec.Struct):
    marks_awarded: float
    feedback: str = ""


class SubmissionOut(msgspec.Struct):
    id: UUID
    assignment_id: UUID
    student_user_id: UUID
    document_id: UUID | None
    submission_text: str
    marks_awarded: float | None
    feedback: str
    submitted_at: datetime


class QuizCreateIn(msgspec.Struct):
    course_offering_id: UUID
    title: str
    questions: list[dict[str, Any]]
    duration_minutes: int = 30
    max_marks: float = 10.0


class QuizOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    title: str
    duration_minutes: int
    max_marks: float


class QuizDetailOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    title: str
    duration_minutes: int
    max_marks: float
    questions: list[dict[str, Any]]


class QuizAttemptIn(msgspec.Struct):
    answers: dict[str, str]
    student_user_id: UUID | None = None


class QuizAttemptOut(msgspec.Struct):
    id: UUID
    quiz_id: UUID
    student_user_id: UUID
    score: float
    submitted_at: datetime


class FeedbackCreateIn(msgspec.Struct):
    course_offering_id: UUID
    rating: int
    comments: str = ""
    student_user_id: UUID | None = None


class FeedbackOut(msgspec.Struct):
    id: UUID
    course_offering_id: UUID
    rating: int
    comments: str


class FeedbackSummaryOut(msgspec.Struct):
    course_offering_id: UUID
    responses_count: int
    average_rating: float
    items: list[FeedbackOut]


class CourseProgressOut(msgspec.Struct):
    course_offering_id: UUID
    student_user_id: UUID
    attendance_percentage: float
    assignments_submitted: int
    assignments_total: int
    assignment_marks_obtained: float
    quizzes_attempted: int
    quiz_marks_obtained: float
