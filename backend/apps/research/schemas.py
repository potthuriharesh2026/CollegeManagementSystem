from __future__ import annotations

from datetime import date
from uuid import UUID

import msgspec


class GrantCreateIn(msgspec.Struct):
    grant_code: str
    title: str
    funding_agency: str
    principal_investigator_id: UUID
    sanctioned_amount: float
    start_date: date
    end_date: date | None = None


class GrantUtilizeIn(msgspec.Struct):
    amount: float
    status: str | None = None


class GrantOut(msgspec.Struct):
    id: UUID
    grant_code: str
    title: str
    funding_agency: str
    sanctioned_amount: float
    utilized_amount: float
    status: str


class PublicationCreateIn(msgspec.Struct):
    title: str
    journal_or_conference: str
    publication_year: int
    lead_author_id: UUID
    indexing: str = "SCOPUS"
    doi: str = ""


class PublicationOut(msgspec.Struct):
    id: UUID
    title: str
    journal_or_conference: str
    indexing: str
    publication_year: int
    doi: str
    lead_author_id: UUID


class PatentCreateIn(msgspec.Struct):
    application_number: str
    title: str
    inventors: list[str]
    filing_date: date
    status: str = "FILED"


class PatentUpdateIn(msgspec.Struct):
    status: str


class PatentOut(msgspec.Struct):
    id: UUID
    application_number: str
    title: str
    status: str
    filing_date: date


class PhdCreateIn(msgspec.Struct):
    scholar_user_id: UUID
    supervisor_user_id: UUID
    registration_number: str
    research_topic: str


class PhdStageUpdateIn(msgspec.Struct):
    stage: str


class PhdOut(msgspec.Struct):
    id: UUID
    registration_number: str
    research_topic: str
    stage: str
    scholar_user_id: UUID | None = None
    supervisor_user_id: UUID | None = None
