from __future__ import annotations

from uuid import UUID

from celery import shared_task

from apps.system.services.governance_service import execute_backup_job_sync


@shared_task(name="apps.system.tasks.run_tenant_backup_task")
def run_tenant_backup_task(institution_id: str, job_id: str) -> str:
    """Celery task to execute a tenant backup/export job."""
    job = execute_backup_job_sync(UUID(institution_id), UUID(job_id))
    return str(job.status)
