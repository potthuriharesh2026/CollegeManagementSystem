from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

import msgspec

from apps.core.pagination import PageMeta


class CycleCreateIn(msgspec.Struct):
    code: str
    name: str
    start_date: date
    end_date: date
    academic_year_id: UUID | None = None


class CycleUpdateIn(msgspec.Struct):
    name: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None


class CycleOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    academic_year_id: UUID | None
    start_date: date
    end_date: date
    is_active: bool


class SeatMatrixUpsertIn(msgspec.Struct):
    cycle_id: UUID
    programme_id: UUID
    category: str = "GENERAL"
    total_seats: int = 60


class SeatMatrixOut(msgspec.Struct):
    id: UUID
    cycle_id: UUID
    programme_id: UUID
    category: str
    total_seats: int
    filled_seats: int
    available_seats: int


class EnquiryCreateIn(msgspec.Struct):
    cycle_id: UUID
    applicant_name: str
    email: str
    phone: str = ""
    programme_id: UUID | None = None
    source: str = "WEBSITE"
    notes: str = ""


class EnquiryUpdateIn(msgspec.Struct):
    status: str | None = None
    notes: str | None = None
    programme_id: UUID | None = None


class EnquiryConvertIn(msgspec.Struct):
    programme_id: UUID | None = None
    category: str = "GENERAL"
    qualifying_score: float = 0.0


class EnquiryOut(msgspec.Struct):
    id: UUID
    cycle_id: UUID
    programme_id: UUID | None
    applicant_name: str
    email: str
    phone: str
    source: str
    status: str
    notes: str
    created_at: datetime


class EnquiryPageOut(msgspec.Struct):
    items: list[EnquiryOut]
    meta: PageMeta


class ApplicationCreateIn(msgspec.Struct):
    cycle_id: UUID
    programme_id: UUID
    applicant_name: str
    email: str
    phone: str = ""
    date_of_birth: date | None = None
    category: str = "GENERAL"
    qualifying_score: float = 0.0


class ApplicationUpdateIn(msgspec.Struct):
    phone: str | None = None
    category: str | None = None
    qualifying_score: float | None = None
    status: str | None = None


class ApplicationOut(msgspec.Struct):
    id: UUID
    application_number: str
    cycle_id: UUID
    programme_id: UUID
    applicant_name: str
    email: str
    phone: str
    category: str
    qualifying_score: float
    entrance_score: float
    merit_rank: int | None
    status: str
    created_at: datetime


class ApplicationPageOut(msgspec.Struct):
    items: list[ApplicationOut]
    meta: PageMeta


class EntranceScoreIn(msgspec.Struct):
    exam_name: str
    roll_number: str
    score: float
    exam_date: date
    max_score: float = 100.0


class EntranceScoreOut(msgspec.Struct):
    id: UUID
    exam_name: str
    roll_number: str
    score: float
    max_score: float
    exam_date: date


class MeritGenerateIn(msgspec.Struct):
    cycle_id: UUID
    programme_id: UUID
    top_n: int = 50


class DocVerifyIn(msgspec.Struct):
    document_id: UUID
    document_type: str
    status: str = "VERIFIED"
    remarks: str = ""


class DocVerifyOut(msgspec.Struct):
    id: UUID
    application_id: UUID
    document_id: UUID
    document_type: str
    status: str
    remarks: str
    verified_at: datetime | None


class OfferCreateIn(msgspec.Struct):
    expires_at: datetime | None = None
    remarks: str = ""


class OfferRespondIn(msgspec.Struct):
    decision: str
    remarks: str = ""


class OfferOut(msgspec.Struct):
    id: UUID
    application_id: UUID
    offer_number: str
    status: str
    offered_at: datetime
    expires_at: datetime | None
    remarks: str


class ApplicationDetailOut(msgspec.Struct):
    application: ApplicationOut
    entrance_score: EntranceScoreOut | None
    verifications: list[DocVerifyOut]
    offer: OfferOut | None


class EnrolIn(msgspec.Struct):
    admission_year: int
    campus_id: UUID | None = None
    department_id: UUID | None = None
    roll_number: str = ""
    create_user_account: bool = True
    password: str = ""


class StudentUpdateIn(msgspec.Struct):
    roll_number: str | None = None
    full_name: str | None = None
    phone: str | None = None
    campus_id: UUID | None = None
    department_id: UUID | None = None
    current_semester: int | None = None
    status: str | None = None


class StudentPromoteIn(msgspec.Struct):
    programme_id: UUID
    from_semester: int
    to_semester: int


class StudentOut(msgspec.Struct):
    id: UUID
    institution_id: UUID
    admission_number: str
    roll_number: str
    full_name: str
    email: str
    phone: str
    programme_id: UUID
    campus_id: UUID | None
    department_id: UUID | None
    admission_year: int
    current_semester: int
    status: str
    user_id: UUID | None


class StudentPageOut(msgspec.Struct):
    items: list[StudentOut]
    meta: PageMeta


class GuardianCreateIn(msgspec.Struct):
    name: str
    relation: str
    phone: str
    email: str = ""
    is_primary: bool = True


class GuardianUpdateIn(msgspec.Struct):
    name: str | None = None
    relation: str | None = None
    phone: str | None = None
    email: str | None = None
    is_primary: bool | None = None


class GuardianOut(msgspec.Struct):
    id: UUID
    student_id: UUID
    name: str
    relation: str
    phone: str
    email: str
    is_primary: bool


class StudentDetailOut(msgspec.Struct):
    student: StudentOut
    guardians: list[GuardianOut]
