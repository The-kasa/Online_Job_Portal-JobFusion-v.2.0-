class ApplicationError(Exception):
    """Base exception for application-domain errors. Views translate these to user messages."""

    default_message = "An application error occurred."

    def __init__(self, message=None, **context):
        self.message = message or self.default_message
        self.context = context
        super().__init__(self.message)


class DuplicateApplicationError(ApplicationError):
    """FR-031: a job seeker cannot apply to the same job twice."""

    default_message = "You have already applied to this job."


class NoActiveResumeError(ApplicationError):
    """FR-030 precondition: seeker must have an active resume before applying."""

    default_message = "Please upload a resume before applying."


class JobNotOpenError(ApplicationError):
    """Job must be published and its deadline in the future."""

    default_message = "This job is no longer accepting applications."


class InvalidStatusTransitionError(ApplicationError):
    """A requested status change violates the allowed state machine."""

    default_message = "That status change is not allowed."


class InterviewNotAllowedError(ApplicationError):
    """Interview can only be scheduled for SHORTLISTED applications."""

    default_message = "Interviews can only be scheduled for shortlisted candidates."
