"""
Domain exceptions for the accounts app.

Views translate these to user messages via messages.error(). Service
functions raise them to communicate business-rule violations without
smuggling HTTP concerns into services.py.
"""


class AccountsDomainError(Exception):
    """Base exception for accounts-domain errors."""

    default_message = "An accounts domain error occurred."

    def __init__(self, message=None, **context):
        self.message = message or self.default_message
        self.context = context
        super().__init__(self.message)


class EmployerAlreadyApprovedError(AccountsDomainError):
    """FR-053: cannot approve an already-approved employer."""

    default_message = "This employer has already been approved."


class EmployerAlreadyRejectedError(AccountsDomainError):
    """FR-053: cannot reject an employer whose profile no longer exists."""

    default_message = "This employer registration no longer exists or has already been processed."


class UserAlreadySuspendedError(AccountsDomainError):
    """FR-055: cannot suspend an already-suspended user."""

    default_message = "This user account is already suspended."


class UserNotSuspendedError(AccountsDomainError):
    """FR-055: cannot reactivate a user who isn't suspended."""

    default_message = "This user account is not currently suspended."


class CannotSuspendAdminError(AccountsDomainError):
    """FR-055: admins cannot suspend other admins via this UI."""

    default_message = "Admin accounts cannot be suspended through this interface."


class CannotSuspendSelfError(AccountsDomainError):
    """FR-055: admins cannot suspend themselves."""

    default_message = "You cannot suspend your own account."


class SuspensionReasonRequiredError(AccountsDomainError):
    """FR-055: suspension actions require a non-empty reason."""

    default_message = "A suspension reason is required."
