from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

import msgspec


class AlumniCreateIn(msgspec.Struct):
    full_name: str
    email: str
    graduation_year: int
    programme_name: str
    current_company: str = ""
    designation: str = ""
    willing_to_mentor: bool = False
    user_id: UUID | None = None


class AlumniUpdateIn(msgspec.Struct):
    current_company: str | None = None
    designation: str | None = None
    willing_to_mentor: bool | None = None


class AlumniOut(msgspec.Struct):
    id: UUID
    full_name: str
    email: str
    graduation_year: int
    programme_name: str
    current_company: str
    designation: str
    willing_to_mentor: bool


class MentorshipCreateIn(msgspec.Struct):
    alumni_id: UUID
    student_user_id: UUID
    topic: str


class MentorshipOut(msgspec.Struct):
    id: UUID
    alumni_id: UUID
    student_user_id: UUID
    topic: str
    status: str


class AlumniEventCreateIn(msgspec.Struct):
    title: str
    event_date: date
    location: str = ""


class AlumniEventOut(msgspec.Struct):
    id: UUID
    title: str
    event_date: date
    location: str
    rsvp_count: int


class DonationCreateIn(msgspec.Struct):
    alumni_id: UUID
    amount: float
    purpose: str = "SCHOLARSHIP_FUND"


class DonationOut(msgspec.Struct):
    id: UUID
    alumni_id: UUID
    amount: float
    purpose: str
    receipt_reference: str
    donated_at: datetime
