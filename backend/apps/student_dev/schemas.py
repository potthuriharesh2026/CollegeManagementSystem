from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

import msgspec


class CounsellingCreateIn(msgspec.Struct):
    student_user_id: UUID
    counsellor_user_id: UUID
    scheduled_at: datetime
    topic: str


class CounsellingUpdateIn(msgspec.Struct):
    status: str | None = None
    confidential_notes: str | None = None


class CounsellingOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    counsellor_user_id: UUID
    scheduled_at: datetime
    topic: str
    status: str
    confidential_notes: str = ""


class MentoringCreateIn(msgspec.Struct):
    mentor_user_id: UUID
    student_user_id: UUID
    meeting_date: date
    summary: str
    action_items: str = ""


class MentoringOut(msgspec.Struct):
    id: UUID
    mentor_user_id: UUID
    student_user_id: UUID
    meeting_date: date
    summary: str
    action_items: str = ""


class GrievanceCreateIn(msgspec.Struct):
    subject: str
    description: str
    category: str = "GENERAL"
    is_anonymous: bool = False


class GrievanceResolveIn(msgspec.Struct):
    status: str = "RESOLVED"
    resolution_notes: str = ""


class GrievanceOut(msgspec.Struct):
    id: UUID
    ticket_number: str
    category: str
    subject: str
    status: str
    resolution_notes: str


class AntiRaggingCreateIn(msgspec.Struct):
    location: str
    incident_date: date
    description: str
    severity: str = "HIGH"


class AntiRaggingUpdateIn(msgspec.Struct):
    status: str
    committee_action: str = ""


class AntiRaggingOut(msgspec.Struct):
    id: UUID
    incident_number: str
    location: str
    severity: str
    status: str
    committee_action: str = ""


class DisciplinaryCreateIn(msgspec.Struct):
    student_user_id: UUID
    incident_summary: str
    action_taken: str
    penalty_type: str = "WARNING"


class DisciplinaryOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    action_taken: str
    penalty_type: str
    issued_at: datetime | None = None


class SurveyCreateIn(msgspec.Struct):
    title: str
    questions: list[dict[str, Any]]


class SurveyOut(msgspec.Struct):
    id: UUID
    title: str
    questions: list[dict[str, Any]]
    is_active: bool


class SurveyRespondIn(msgspec.Struct):
    answers: dict[str, Any]
    respondent_user_id: UUID | None = None


class SurveyResponseOut(msgspec.Struct):
    id: UUID
    survey_id: UUID
    respondent_user_id: UUID


class SurveyAnalyticsOut(msgspec.Struct):
    survey_id: UUID
    title: str
    total_responses: int
    numeric_averages: dict[str, float]


class WelfareCreateIn(msgspec.Struct):
    student_user_id: UUID
    scheme_name: str
    amount_requested: float


class WelfareOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    scheme_name: str
    amount_requested: float
    status: str
