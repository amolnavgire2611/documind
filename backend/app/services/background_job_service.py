# Author: Amol Navgire
"""Background job tracking service."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session

from app.models.models import BackgroundJob


def create_job(
    session: Session,
    user_id: Optional[UUID],
    task_name: str,
) -> BackgroundJob:
    job = BackgroundJob(
        user_id=user_id,
        task_name=task_name,
        status="queued",
        progress=0,
        created_at=datetime.now(timezone.utc),
    )
    session.add(job)
    session.flush()
    return job


def update_job(
    session: Session,
    job_id: UUID,
    *,
    status: Optional[str] = None,
    progress: Optional[int] = None,
    error_message: Optional[str] = None,
    result: Optional[dict] = None,
    started_at: Optional[datetime] = None,
    completed_at: Optional[datetime] = None,
) -> Optional[BackgroundJob]:
    job = session.get(BackgroundJob, job_id)
    if not job:
        return None
    if status is not None:
        job.status = status
    if progress is not None:
        job.progress = progress
    if error_message is not None:
        job.error_message = error_message
    if result is not None:
        job.result = result
    if started_at is not None:
        job.started_at = started_at
    if completed_at is not None:
        job.completed_at = completed_at
    session.add(job)
    session.flush()
    return job