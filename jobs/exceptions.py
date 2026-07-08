"""
Domain exceptions for the jobs app.
"""


class JobsDomainError(Exception):
    """Base exception for jobs-domain errors."""

    default_message = "A jobs domain error occurred."

    def __init__(self, message=None, **context):
        self.message = message or self.default_message
        self.context = context
        super().__init__(self.message)


class JobNotPendingApprovalError(JobsDomainError):
    """FR-054: cannot approve/reject a job not in PENDING_APPROVAL state."""

    default_message = "This job is not currently awaiting approval."


class JobNotPublishedError(JobsDomainError):
    """FR-054: cannot suspend a job that isn't currently published."""

    default_message = "This job is not currently published."


class RejectionReasonRequiredError(JobsDomainError):
    """FR-054: rejection actions require a non-empty reason."""

    default_message = "A rejection reason is required."


class SuspensionReasonRequiredError(JobsDomainError):
    """FR-054: suspension actions require a non-empty reason."""

    default_message = "A suspension reason is required."
