from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

import msgspec


class ClearanceUpdateIn(msgspec.Struct):
    student_user_id: UUID
    library_cleared: bool = False
    hostel_cleared: bool = False
    finance_cleared: bool = False
    lab_cleared: bool = False


class ClearanceOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    library_cleared: bool
    hostel_cleared: bool
    finance_cleared: bool
    lab_cleared: bool
    all_cleared: bool


class ConvocationCreateIn(msgspec.Struct):
    code: str
    name: str
    ceremony_date: date
    venue: str = ""


class ConvocationOut(msgspec.Struct):
    id: UUID
    code: str
    name: str
    ceremony_date: date
    venue: str = ""


class CertificateIssueIn(msgspec.Struct):
    student_user_id: UUID
    programme_name: str
    cgpa: float
    convocation_id: UUID | None = None
    award_class: str = "First Class with Distinction"


class CertificateOut(msgspec.Struct):
    id: UUID
    student_user_id: UUID
    certificate_number: str
    verification_code: str
    programme_name: str
    cgpa: float
    award_class: str
    revoked: bool
    issued_at: datetime


class CertificateVerifyOut(msgspec.Struct):
    valid: bool
    certificate_number: str
    programme_name: str
    cgpa: float
    award_class: str
    issued_at: datetime
