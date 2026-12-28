from __future__ import annotations

from datetime import datetime
from uuid import UUID

import msgspec


class AccredCycleCreateIn(msgspec.Struct):
    framework: str
    code: str
    title: str
    academic_year_code: str = "2026-27"


class AccredCycleUpdateIn(msgspec.Struct):
    status: str
    title: str | None = None


class AccredCycleOut(msgspec.Struct):
    id: UUID
    framework: str
    code: str
    title: str
    academic_year_code: str
    status: str


class AccredCycleSummaryOut(msgspec.Struct):
    cycle_id: UUID
    code: str
    metrics_count: int
    evidence_count: int
    active_students: int
    active_employees: int
    publications_count: int
    patents_count: int
    certificates_issued: int


class MetricCreateIn(msgspec.Struct):
    cycle_id: UUID
    criterion_code: str
    title: str
    target_value: float = 100.0
    achieved_value: float = 0.0
    narrative: str = ""


class MetricOut(msgspec.Struct):
    id: UUID
    cycle_id: UUID
    criterion_code: str
    title: str
    target_value: float
    achieved_value: float


class EvidenceLinkIn(msgspec.Struct):
    metric_id: UUID
    document_id: UUID
    title: str
    verified: bool = True


class EvidenceOut(msgspec.Struct):
    id: UUID
    metric_id: UUID
    document_id: UUID
    title: str
    verified: bool


class AuditReportGenerateIn(msgspec.Struct):
    cycle_id: UUID
    summary: str = ""


class AuditReportOut(msgspec.Struct):
    id: UUID
    cycle_id: UUID
    report_number: str
    overall_score: float
    summary: str
    generated_at: datetime
