"""
Business logic for the applications app.

All functions are keyword-only (enforces clarity at call sites).
All writes wrapped in transaction.atomic() (NFR-REL-03).
Notification / activity-log side effects are TODO-stubbed for M8.
"""

import logging

from django.db import transaction
from django.utils import timezone

from applications.exceptions import (
    DuplicateApplicationError,
    InterviewNotAllowedError,
    InvalidStatusTransitionError,
    JobNotOpenError,
    NoActiveResumeError,
)
from applications.models import Application, Interview
from jobs.models import Job

logger = logging.getLogger(__name__)


@transaction.atomic  # NFR-REL-03
def submit_application(*, job, job_seeker, cover_letter=""):
    """
    Submit an application from job_seeker to job.

    FR-030: one-click apply using profile + active resume.
    FR-031: prevents duplicates (enforced at both service and DB unique_together).
    NFR-REL-03: multi-step write wrapped in transaction.atomic().

    Args:
        job: jobs.Job instance
        job_seeker: accounts.JobSeekerProfile instance
        cover_letter: optional TextField content

    Returns:
        Application instance (freshly created)

    Raises:
        JobNotOpenError: job.status != PUBLISHED or deadline passed
        NoActiveResumeError: job_seeker has no is_active=True resume
        DuplicateApplicationError: already applied
    """
    # 1. Validate job open
    if job.status != Job.Status.PUBLISHED:
        raise JobNotOpenError()
    if job.deadline < timezone.localdate():
        raise JobNotOpenError("This job's application deadline has passed.")

    # 2. Locate active resume (snapshot for PROTECT preservation)
    active_resume = job_seeker.resumes.filter(is_active=True).first()
    if active_resume is None:
        raise NoActiveResumeError()

    # 3. Guard duplicate (defensive — DB unique_together is the ultimate safety net)
    if Application.objects.filter(job=job, job_seeker=job_seeker).exists():
        raise DuplicateApplicationError()

    # 4. Create the row
    application = Application.objects.create(
        job=job,
        job_seeker=job_seeker,
        resume=active_resume,
        cover_letter=cover_letter,
    )

    logger.info(
        "Application submitted",
        extra={"application_id": application.pk, "job_id": job.pk, "job_seeker_id": job_seeker.pk},
    )
    return application


# Allowed status transitions. Terminal states (rejected, hired) cannot transition further.
ALLOWED_TRANSITIONS = {
    Application.Status.SUBMITTED: {
        Application.Status.UNDER_REVIEW,
        Application.Status.SHORTLISTED,
        Application.Status.REJECTED,
    },
    Application.Status.UNDER_REVIEW: {
        Application.Status.SHORTLISTED,
        Application.Status.REJECTED,
    },
    Application.Status.SHORTLISTED: {
        Application.Status.HIRED,
        Application.Status.REJECTED,
    },
    Application.Status.REJECTED: set(),  # terminal
    Application.Status.HIRED: set(),  # terminal
}


@transaction.atomic
def change_application_status(*, application, new_status, actor):
    """
    Update application status per the allowed state machine.

    FR-034: employer can shortlist/reject a candidate.
    Notification firing is stubbed here (see TODO for M8).

    Args:
        application: Application instance (should be fetched with select_for_update()
            by the caller if concurrent updates are a concern)
        new_status: one of Application.Status
        actor: User performing the change (for logging + future audit)

    Returns:
        The updated Application

    Raises:
        InvalidStatusTransitionError: transition not allowed by the state machine
    """
    current = application.status
    if new_status not in ALLOWED_TRANSITIONS.get(current, set()):
        raise InvalidStatusTransitionError(f"Cannot move application from '{current}' to '{new_status}'.")

    application.status = new_status
    application.save(update_fields=["status", "updated_at"])

    logger.info(
        "Application status changed",
        extra={
            "application_id": application.pk,
            "from": current,
            "to": new_status,
            "actor_id": actor.pk,
        },
    )

    # TODO: M8 — fire notification to job seeker via notifications.services.notify()
    # TODO: M8 — write ActivityLog entry (actor, action='application.status_change', ...)

    return application


@transaction.atomic
def schedule_interview(*, application, scheduled_at, mode, location_or_link, notes="", actor):
    """
    Schedule an interview for a shortlisted application.

    FR-035: employer can schedule an interview for a shortlisted candidate.

    Args:
        application: Application instance
        scheduled_at: timezone-aware datetime in the future
        mode: Interview.Mode value
        location_or_link: address (onsite) or URL (remote)
        notes: optional
        actor: User performing the schedule (for logging)

    Returns:
        Interview instance

    Raises:
        InterviewNotAllowedError: application.status != SHORTLISTED
    """
    if application.status != Application.Status.SHORTLISTED:
        raise InterviewNotAllowedError()

    interview = Interview.objects.create(
        application=application,
        scheduled_at=scheduled_at,
        mode=mode,
        location_or_link=location_or_link,
        notes=notes,
    )

    logger.info(
        "Interview scheduled",
        extra={"interview_id": interview.pk, "application_id": application.pk, "actor_id": actor.pk},
    )

    # TODO: M8 — notify job seeker of interview scheduled
    # TODO: M8 — write ActivityLog entry

    return interview
