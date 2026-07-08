"""
Business logic for the jobs app.

Currently covers:
- Applicant count helpers (M5): get_applicant_count, annotate_applicant_counts
- Admin actions (M7, FR-054): approve_job, reject_job, suspend_job

All functions are keyword-only. Read-only helpers may skip
transaction.atomic(); moderation actions require it.
"""

import logging

from django.db import transaction
from django.db.models import Count
from django.urls import reverse

from core.services import write_audit_log
from jobs.exceptions import (
    JobNotPendingApprovalError,
    JobNotPublishedError,
    RejectionReasonRequiredError,
    SuspensionReasonRequiredError,
)
from jobs.models import Job, SavedJob
from notifications.services import notify

logger = logging.getLogger(__name__)


def get_applicant_count(*, job):
    """
    Return the number of applications for a given job.

    Used by employer views/templates to show an "Applicants (N)" link.

    Args:
        job: jobs.Job instance

    Returns:
        int
    """
    return job.applications.count()


def annotate_applicant_counts(*, queryset):
    """
    Annotate a Job queryset with an 'applicant_count' attribute.

    Preferred over calling get_applicant_count() in a loop — that's N+1.
    Used by the employer's job list page (employer_job_list.html).

    Args:
        queryset: a QuerySet of jobs.Job

    Returns:
        QuerySet with an applicant_count annotation
    """
    return queryset.annotate(applicant_count=Count("applications"))


# ─── M7 admin actions on jobs (FR-054) ───────────────────────
# Follows applications/services.py structure and M5 jobs/services.py
# conventions (keyword-only, atomic, docstrings). M8a wires
# notify()/write_audit_log() calls into each of the three functions below.


@transaction.atomic
def approve_job(*, job, actor):
    """
    Approve a pending job posting.

    FR-054. Publishes the job so it appears in search and applications show
    the "Apply now" button (per M5's FR-030 button state matrix in
    job_detail.html).

    Args:
        job: jobs.Job instance
        actor: accounts.User (admin) performing the approval

    Returns:
        The updated Job

    Raises:
        JobNotPendingApprovalError: job.status != PENDING_APPROVAL
    """
    if job.status != Job.Status.PENDING_APPROVAL:
        raise JobNotPendingApprovalError()

    before_state = {"status": job.status}

    job.status = Job.Status.PUBLISHED
    job.approved_by = actor
    job.save(update_fields=["status", "approved_by"])

    after_state = {"status": job.status}

    logger.info(
        "job.approved",
        extra={"job_id": job.pk, "actor_id": actor.pk},
    )

    # FR-041
    notify(
        user=job.company.employer_profile.user,
        type="job.approved",
        message=f"Your job '{job.title}' has been approved and is now published.",
        related_url=reverse("jobs:detail", kwargs={"slug": job.slug}),
    )
    # FR-075
    write_audit_log(
        actor=actor,
        action_type="approve",
        target=job,
        before_state=before_state,
        after_state=after_state,
    )

    return job


@transaction.atomic
def reject_job(*, job, actor, reason):
    """
    Reject a pending job posting.

    FR-054. Sets status to REJECTED and stores the reason in
    Job.rejection_reason (added in Phase 1) so the employer can see why
    their job was not approved.

    Args:
        job: jobs.Job instance
        actor: accounts.User (admin) performing the rejection
        reason: non-empty string explaining the rejection

    Returns:
        The updated Job

    Raises:
        JobNotPendingApprovalError: job.status != PENDING_APPROVAL
        RejectionReasonRequiredError: reason is empty or whitespace-only
    """
    if job.status != Job.Status.PENDING_APPROVAL:
        raise JobNotPendingApprovalError()
    if not reason or not reason.strip():
        raise RejectionReasonRequiredError()

    before_state = {"status": job.status, "rejection_reason": job.rejection_reason}

    job.status = Job.Status.REJECTED
    job.rejection_reason = reason.strip()
    job.save(update_fields=["status", "rejection_reason"])

    after_state = {"status": job.status, "rejection_reason": job.rejection_reason}

    logger.info(
        "job.rejected",
        extra={
            "job_id": job.pk,
            "actor_id": actor.pk,
            "reason": reason.strip(),
        },
    )

    # FR-041
    notify(
        user=job.company.employer_profile.user,
        type="job.rejected",
        message=f"Your job '{job.title}' was not approved. Reason: {reason.strip()}",
        related_url=reverse("jobs:edit", kwargs={"slug": job.slug}),
    )
    # FR-075
    write_audit_log(
        actor=actor,
        action_type="reject",
        target=job,
        before_state=before_state,
        after_state=after_state,
    )

    return job


@transaction.atomic
def suspend_job(*, job, actor, reason):
    """
    Suspend a currently published job.

    FR-054. Design decision: a first-class Job.Status.SUSPENDED choice was
    added (not a reuse of ARCHIVED) — "admin suspended this" and "employer
    archived this themselves" are different facts worth being able to
    filter/report on separately later. The migration for this was verified
    empirically to be a trivial AlterField with no data migration (Phase 2
    audit). The reason is stored in the dedicated Job.suspension_reason
    field, not rejection_reason — a suspended job was previously published,
    not merely never-approved, so it carries a distinct user-facing message.

    Args:
        job: jobs.Job instance
        actor: accounts.User (admin) performing the suspension
        reason: non-empty string explaining the suspension

    Returns:
        The updated Job

    Raises:
        JobNotPublishedError: job.status != PUBLISHED
        SuspensionReasonRequiredError: reason is empty or whitespace-only
    """
    if job.status != Job.Status.PUBLISHED:
        raise JobNotPublishedError()
    if not reason or not reason.strip():
        raise SuspensionReasonRequiredError()

    before_state = {"status": job.status, "suspension_reason": job.suspension_reason}

    job.status = Job.Status.SUSPENDED
    job.suspension_reason = reason.strip()
    job.save(update_fields=["status", "suspension_reason"])

    after_state = {"status": job.status, "suspension_reason": job.suspension_reason}

    logger.info(
        "job.suspended",
        extra={
            "job_id": job.pk,
            "actor_id": actor.pk,
            "reason": reason.strip(),
        },
    )

    # FR-041
    notify(
        user=job.company.employer_profile.user,
        type="job.suspended",
        message=(
            f"Your job '{job.title}' has been suspended by an administrator. "
            f"Reason: {reason.strip()}"
        ),
        related_url=reverse("jobs:edit", kwargs={"slug": job.slug}),
    )
    # FR-075
    write_audit_log(
        actor=actor,
        action_type="suspend",
        target=job,
        before_state=before_state,
        after_state=after_state,
    )

    return job


# ─── M8b-i SavedJob services (FR-077, FR-078) ─────────────────
# Distinction (Rule 12): SavedJob is a job seeker's saved-for-later
# marker, distinct from Application (a formal apply). A user may save
# a job without applying, or apply without saving.
#
# Idempotency: both save_job() and unsave_job() are idempotent — a
# double-click "Save" doesn't error, and neither does clicking
# "Unsave" on an unsaved job. Consistent with M8a's
# Notification.mark_read() idempotency pattern.


def save_job(*, job_seeker, job):
    """
    Save a job for a job seeker. Idempotent.

    FR-077: job seeker can save a job for later.

    Args:
        job_seeker: accounts.JobSeekerProfile instance
        job: jobs.Job instance

    Returns:
        Tuple (SavedJob instance, bool created).
        - created=True if a new SavedJob row was created
        - created=False if the job was already saved (idempotent,
          existing row returned)
    """
    saved, created = SavedJob.objects.get_or_create(job=job, job_seeker=job_seeker)
    if created:
        logger.info(
            "saved_job.created",
            extra={"saved_job_id": saved.pk, "job_id": job.pk, "job_seeker_id": job_seeker.pk},
        )
    return saved, created


def unsave_job(*, job_seeker, job):
    """
    Unsave a job for a job seeker. Idempotent.

    FR-077 (inverse): clicking unsave when not saved is a no-op.

    Args:
        job_seeker: accounts.JobSeekerProfile instance
        job: jobs.Job instance

    Returns:
        bool: True if a row was actually deleted, False if the job was
        not saved (idempotent no-op).
    """
    deleted_count, _ = SavedJob.objects.filter(job=job, job_seeker=job_seeker).delete()
    if deleted_count > 0:
        logger.info(
            "saved_job.removed",
            extra={"job_id": job.pk, "job_seeker_id": job_seeker.pk},
        )
    return deleted_count > 0


def get_saved_jobs(*, job_seeker):
    """
    Return a queryset of a job seeker's saved jobs, ordered by
    -saved_at (Meta.ordering).

    FR-078: job seeker can view their saved jobs list.

    select_related on job/company/category avoids N+1 in the list
    template's per-row rendering — matches applications/services.py's
    select_related pattern for Application list views.

    Args:
        job_seeker: accounts.JobSeekerProfile instance

    Returns:
        QuerySet of SavedJob instances with prefetched relations.
    """
    return SavedJob.objects.filter(job_seeker=job_seeker).select_related(
        "job", "job__company", "job__category"
    )


def count_saved_jobs(*, job_seeker):
    """
    Return the count of a job seeker's saved jobs.

    Used by dashboard.services.get_job_seeker_stats — replaces the M6
    stub that named core.services.count_saved_jobs as its target. Per
    Rule 8 refinement (M8b-i Phase 0): that stub's module path was a
    speculative placeholder written before SavedJob's actual home was
    decided; per docs/08's explicit jobs-app placement, this function's
    correct home is jobs/services.py.

    Args:
        job_seeker: accounts.JobSeekerProfile instance

    Returns:
        int: number of saved jobs
    """
    return SavedJob.objects.filter(job_seeker=job_seeker).count()
