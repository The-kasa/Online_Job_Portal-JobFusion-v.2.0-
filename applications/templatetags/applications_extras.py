from django import template

register = template.Library()

STATUS_COLOR = {
    # Application.Status
    "submitted": "secondary",
    "under_review": "info",
    "shortlisted": "primary",
    "rejected": "danger",
    "hired": "success",
    # Interview.Status
    "scheduled": "info",
    "completed": "success",
    "cancelled": "secondary",
    # Employer approval status (M6 dashboard) — additive only, no existing
    # key's meaning changed.
    "approved": "success",
    "pending": "warning",
    "unapproved": "warning",
    # Job.Status (M7) — additive only. "rejected" is already covered above
    # (shared string value with Application.Status.REJECTED, same "danger"
    # meaning applies). This dict was never extended for Job statuses when
    # employer_job_list.html / job_detail.html were built (M4, before this
    # partial existed) — discovered via Phase 4b's live rendering test.
    "draft": "secondary",
    "pending_approval": "warning",
    "published": "success",
    "archived": "secondary",
    "suspended": "danger",
}


@register.filter
def status_color(status_value):
    return STATUS_COLOR.get(status_value, "secondary")
