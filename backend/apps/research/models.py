from __future__ import annotations

from django.db import models

from apps.core.models import TenantScopedModel


class ResearchGrant(TenantScopedModel):
    """Sponsored research project / funding grant."""

    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Proposed"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"

    grant_code = models.CharField(max_length=64)
    title = models.CharField(max_length=255)
    funding_agency = models.CharField(max_length=128)
    principal_investigator_id = models.UUIDField(db_index=True)
    sanctioned_amount = models.DecimalField(max_digits=14, decimal_places=2)
    utilized_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        db_table = "res_grant"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "grant_code"], name="uq_res_grant_inst_code"
            )
        ]


class Publication(TenantScopedModel):
    """Peer-reviewed journal/conference publication."""

    title = models.CharField(max_length=255)
    journal_or_conference = models.CharField(max_length=255)
    indexing = models.CharField(max_length=32, default="SCOPUS")
    doi = models.CharField(max_length=128, blank=True, default="")
    publication_year = models.PositiveSmallIntegerField()
    lead_author_id = models.UUIDField(db_index=True)

    class Meta:
        db_table = "res_publication"


class PatentRecord(TenantScopedModel):
    """Patent filing and grant tracker."""

    class Status(models.TextChoices):
        FILED = "FILED", "Filed"
        PUBLISHED = "PUBLISHED", "Published"
        GRANTED = "GRANTED", "Granted"

    application_number = models.CharField(max_length=64)
    title = models.CharField(max_length=255)
    inventors = models.JSONField(default=list)
    filing_date = models.DateField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.FILED)

    class Meta:
        db_table = "res_patent"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "application_number"], name="uq_res_pat_inst_num"
            )
        ]


class PhdScholar(TenantScopedModel):
    """Doctoral scholar registration and milestone progress."""

    class Stage(models.TextChoices):
        COURSEWORK = "COURSEWORK", "Coursework"
        SYNOPSIS = "SYNOPSIS", "Synopsis"
        THESIS_SUBMITTED = "THESIS_SUBMITTED", "Thesis Submitted"
        AWARDED = "AWARDED", "Awarded"

    scholar_user_id = models.UUIDField(db_index=True)
    supervisor_user_id = models.UUIDField(db_index=True)
    registration_number = models.CharField(max_length=64)
    research_topic = models.CharField(max_length=255)
    stage = models.CharField(max_length=24, choices=Stage.choices, default=Stage.COURSEWORK)

    class Meta:
        db_table = "res_phd_scholar"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "registration_number"], name="uq_res_phd_inst_reg"
            )
        ]


class ResearchProject(TenantScopedModel):
    """Institutional or sponsored research project (distinct from funding grant)."""

    class Status(models.TextChoices):
        PROPOSED = "PROPOSED", "Proposed"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"

    project_code = models.CharField(max_length=64)
    title = models.CharField(max_length=255)
    department_id = models.UUIDField(null=True, blank=True)
    principal_investigator_id = models.UUIDField(db_index=True)
    grant = models.ForeignKey(
        ResearchGrant, on_delete=models.SET_NULL, null=True, blank=True, related_name="projects"
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        db_table = "res_project"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "project_code"], name="uq_res_proj_inst_code"
            )
        ]


class ResearchEvent(TenantScopedModel):
    """Conference, seminar, or research workshop hosted or attended."""

    title = models.CharField(max_length=255)
    event_type = models.CharField(max_length=32, default="CONFERENCE")
    event_date = models.DateField()
    venue = models.CharField(max_length=255, blank=True, default="")
    organizer_user_id = models.UUIDField(null=True, blank=True)
    participant_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "res_event"
