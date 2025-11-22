"""APScheduler setup and job management."""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger
from datetime import datetime
from typing import Optional
import asyncio

from .models import get_session, ScheduleJob, JobStatus
from .telemetry import get_logger
from linkedin.client import publish_post

logger = get_logger(__name__)
scheduler: Optional[BackgroundScheduler] = None


def init_scheduler() -> BackgroundScheduler:
    """Initialize the background scheduler."""
    global scheduler
    scheduler = BackgroundScheduler()
    scheduler.start()
    logger.info("Scheduler initialized")
    return scheduler


def add_job_for_draft(draft_id: int, run_at: datetime, timezone: str = "Asia/Kolkata") -> str:
    """Schedule a draft for publishing."""
    if not scheduler:
        raise RuntimeError("Scheduler not initialized")
    
    job_id = f"publish_draft_{draft_id}_{int(run_at.timestamp())}"
    
    # Add job to scheduler
    job = scheduler.add_job(
        func=_publish_scheduled_draft,
        trigger=DateTrigger(run_date=run_at),
        args=[draft_id],
        id=job_id,
        replace_existing=True
    )
    
    # Store in database
    with get_session() as session:
        schedule_job = ScheduleJob(
            draft_id=draft_id,
            run_at=run_at,
            tz=timezone,
            status=JobStatus.PENDING
        )
        session.add(schedule_job)
        session.commit()
    
    logger.info("Scheduled job added", draft_id=draft_id, run_at=run_at)
    return job_id


def _publish_scheduled_draft(draft_id: int) -> None:
    """Publish a scheduled draft (called by scheduler)."""
    try:
        with get_session() as session:
            # Get the draft
            from .models import Draft
            draft = session.get(Draft, draft_id)
            if not draft:
                logger.error("Draft not found for scheduled job", draft_id=draft_id)
                return
            
            # Publish to LinkedIn
            result = publish_post(draft.text)
            
            # Update job status
            schedule_job = session.query(ScheduleJob).filter(
                ScheduleJob.draft_id == draft_id,
                ScheduleJob.status == JobStatus.PENDING
            ).first()
            
            if schedule_job:
                schedule_job.status = JobStatus.COMPLETED
                schedule_job.external_post_id = result.get("id")
                session.add(schedule_job)
            
            # Update draft status
            draft.status = DraftStatus.PUBLISHED
            session.add(draft)
            session.commit()
            
            logger.info("Successfully published scheduled draft", 
                       draft_id=draft_id, post_id=result.get("id"))
            
    except Exception as e:
        logger.error("Failed to publish scheduled draft", 
                    draft_id=draft_id, error=str(e))
        # Update job status to failed
        with get_session() as session:
            schedule_job = session.query(ScheduleJob).filter(
                ScheduleJob.draft_id == draft_id,
                ScheduleJob.status == JobStatus.PENDING
            ).first()
            if schedule_job:
                schedule_job.status = JobStatus.FAILED
                session.add(schedule_job)
                session.commit()


def cancel_job(job_id: str) -> bool:
    """Cancel a scheduled job."""
    if not scheduler:
        return False
    
    try:
        scheduler.remove_job(job_id)
        logger.info("Job cancelled", job_id=job_id)
        return True
    except Exception as e:
        logger.error("Failed to cancel job", job_id=job_id, error=str(e))
        return False


def shutdown_scheduler() -> None:
    """Shutdown the scheduler gracefully."""
    global scheduler
    if scheduler:
        scheduler.shutdown()
        scheduler = None
        logger.info("Scheduler shutdown")