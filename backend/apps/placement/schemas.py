from __future__ import annotations

from datetime import date
from uuid import UUID

import msgspec


class EmployerCreateIn(msgspec.Struct):
    code: str
    name: str
    industry: str = ""
    contact_email: str = ""


class EmployerUpdateIn(msgspec.Struct):
    name: str | None = None
    industry: str | None = None
    contact_email: str | None = None
    is_active: bool | None = None


class EmployerOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    industry: str
    contact_email: str = ""
    is_active: bool = True


class DriveCreateIn(msgspec.Struct):
    employer_id: UUID
    title: str
    drive_date: date
    drive_type: str = "FULL_TIME"
    min_cgpa: float = 0.0
    ctc_lpa: float = 0.0


class DriveUpdateIn(msgspec.Struct):
    min_cgpa: float | None = None
    ctc_lpa: float | None = None
    is_open: bool | None = None


class DriveOut(msgspec.Struct):
    id: UUID
    employer_id: UUID
    title: str
    drive_type: str
    min_cgpa: float
    ctc_lpa: float
    drive_date: date
    is_open: bool = True


class DriveApplyIn(msgspec.Struct):
    student_user_id: UUID
    cgpa: float


class DriveAppStatusIn(msgspec.Struct):
    status: str


class DriveAppOut(msgspec.Struct):
    id: UUID
    drive_id: UUID
    student_user_id: UUID
    cgpa_snapshot: float
    status: str


class OfferIssueIn(msgspec.Struct):
    application_id: UUID
    role_title: str
    ctc_lpa: float
    joining_date: date | None = None


class OfferOut(msgspec.Struct):
    id: UUID
    application_id: UUID
    role_title: str
    ctc_lpa: float
    accepted: bool


class InternshipCreateIn(msgspec.Struct):
    student_user_id: UUID
    employer_id: UUID
    role_title: str
    start_date: date
    end_date: date
    stipend_monthly: float = 0.0


class InternshipOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    employer_id: UUID
    role_title: str
    start_date: date
    end_date: date
    stipend_monthly: float
    completed: bool
