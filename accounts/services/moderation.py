"""
Admin moderation services for the accounts app.

Covers:
- Employer approval / rejection (M7, FR-053)
- User suspension / reactivation (M7, FR-055)

Moderation functions (M7) additionally:
- Are keyword-only (matches services convention)
- Are wrapped in @transaction.atomic (NFR-REL-03)
- Raise domain-specific exceptions from accounts.exceptions
- Call notifications.services.notify() and/or core.services.write_audit_log()
  (M8a, FR-041/FR-075) — see each function for which one applies.
  suspend_user/reactivate_user are audit-only: notification delivery for
  those two is owned by accounts/signals.py's
  on_user_suspension_state_changed receiver, to avoid duplicate delivery.

Actor tracking (who performed the action) is captured explicitly in each
moderation function's signature. This is the discipline established in
M5's design note on signals-vs-services: signals lose actor context, so
actor-scoped writes belong in services.
"""

import logging

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.exceptions import (
    CannotSuspendAdminError,
    CannotSuspendSelfError,
    EmployerAlreadyApprovedError,
    SuspensionReasonRequiredError,
    UserAlreadySuspendedError,
    UserNotSuspendedError,
)
from accounts.models import User
from core.services import write_audit_log
from notifications.services import notify

logger = logging.getLogger(__name__)


@transaction.atomic
def approve_employer(*, employer_profile, actor):
    """
    Approve a pending employer registration.

    FR-053. Idempotency is NOT provided — a second call raises
    EmployerAlreadyApprovedError. Views should render the approve action
    only when is_approved is False.

    Args:
        employer_profile: accounts.EmployerProfile instance
        actor: accounts.User (admin) performing the approval

    Returns:
        The updated EmployerProfile

    Raises:
        EmployerAlreadyApprovedError: employer_profile.is_approved is already True
    """
    if employer_profile.is_approved:
        raise EmployerAlreadyApprovedError()

    before_state = {"is_approved": employer_profile.is_approved}

    employer_profile.is_approved = True
    employer_profile.approved_at = timezone.now()
    employer_profile.approved_by = actor
    employer_profile.save(update_fields=["is_approved", "approved_at", "approved_by"])

    after_state = {"is_approved": employer_profile.is_approved}

    logger.info(
        "employer.approved",
        extra={
            "employer_profile_id": employer_profile.pk,
            "user_id": employer_profile.user_id,
            "actor_id": actor.pk,
        },
    )

    # FR-041
    notify(
        user=employer_profile.user,
        type="employer.approved",
        message="Your employer account has been approved. You can now post jobs.",
        related_url=reverse("dashboard:employer"),
    )
    # FR-075
    write_audit_log(
        actor=actor,
        action_type="approve",
        target=employer_profile,
        before_state=before_state,
        after_state=after_state,
    )

    return employer_profile


@transaction.atomic
def reject_employer(*, employer_profile, actor, reason):
    """
    Reject an employer registration.

    FR-053. Design decision: rejection DELETES the EmployerProfile
    (cascading to the User via the OneToOne + on_delete=CASCADE
    established in M2). This is deliberate:

    - A "rejected" record with no path forward is dead weight
    - Deletion frees the email/username for a fresh registration
    - The audit trail (M8) captures the rejection reason and admin actor
      before the row is deleted, preserving accountability

    The reason is captured in the log entry NOW (Phase 2) and will be
    written to the AuditLog in M8 via the TODO stub.

    Args:
        employer_profile: accounts.EmployerProfile instance
        actor: accounts.User (admin) performing the rejection
        reason: non-empty string explaining the rejection

    Returns:
        None (the profile is deleted)

    Raises:
        SuspensionReasonRequiredError: reason is empty or whitespace-only
    """
    if not reason or not reason.strip():
        raise SuspensionReasonRequiredError("A rejection reason is required.")

    user = employer_profile.user
    employer_profile_id = employer_profile.pk
    user_id = user.pk

    logger.info(
        "employer.rejected",
        extra={
            "employer_profile_id": employer_profile_id,
            "user_id": user_id,
            "actor_id": actor.pk,
            "reason": reason.strip(),
        },
    )

    # FR-075: audit write BEFORE deletion — object_id must be captured
    # while employer_profile.pk still exists; Django sets pk to None
    # after .delete() runs (verified empirically, Phase 3a).
    write_audit_log(
        actor=actor,
        action_type="reject",
        target=employer_profile,
        before_state={"is_approved": False, "user_email": user.email},
        after_state={"deleted": True, "reason": reason.strip()},
    )
    # FR-041: notification MUST fire before the delete cascade, or the
    # user reference would be dangling.
    #
    # NOTE: the in-app Notification row created here is cascaded away by
    # user.delete() below (Notification.user is on_delete=CASCADE) — it
    # is created and destroyed within this same transaction and never
    # durably exists. Email delivery happens outside the DB transaction
    # and persists. For this specific event, in-app is meaningless
    # anyway — the recipient's account is being deleted and they cannot
    # log in to see it. Accepted as a deliberate consequence per M8a
    # Phase 3a's finding; do not "helpfully" remove this call — email is
    # the only channel that reaches this recipient. See
    # docs/milestones/M8a_completion_summary.md.
    notify(
        user=user,
        type="employer.rejected",
        message=f"Your employer account registration was not approved. Reason: {reason.strip()}",
        related_url="",
    )

    # Delete AFTER logging and AFTER the notification/audit write (they
    # need the user reference).
    user.delete()  # cascades to EmployerProfile via OneToOne


@transaction.atomic
def suspend_user(*, user, actor, reason):
    """
    Suspend a user account.

    FR-055. Flips is_suspended AND is_active atomically to True/False
    respectively, so Django's default AuthenticationBackend blocks login
    immediately without a custom backend (per Phase 1 design decision).

    Guards:
    - actor must not be user (cannot suspend self)
    - user.role must not be ADMIN (admins cannot suspend other admins;
      that's a superuser-only action outside this UI)
    - reason must be non-empty

    Args:
        user: accounts.User instance to suspend
        actor: accounts.User (admin) performing the suspension
        reason: non-empty string explaining the suspension

    Returns:
        The updated User

    Raises:
        CannotSuspendSelfError: user == actor
        CannotSuspendAdminError: user.role == ADMIN
        UserAlreadySuspendedError: user.is_suspended is already True
        SuspensionReasonRequiredError: reason is empty or whitespace-only
    """
    if user.pk == actor.pk:
        raise CannotSuspendSelfError()
    if user.role == User.Role.ADMIN:
        raise CannotSuspendAdminError()
    if user.is_suspended:
        raise UserAlreadySuspendedError()
    if not reason or not reason.strip():
        raise SuspensionReasonRequiredError()

    before_state = {
        "is_suspended": user.is_suspended,
        "is_active": user.is_active,
        "suspension_reason": user.suspension_reason,
    }

    user.is_suspended = True
    user.is_active = False  # blocks login via Django's default backend
    user.suspension_reason = reason.strip()
    user.suspended_at = timezone.now()
    user.suspended_by = actor
    user.save(
        update_fields=[
            "is_suspended",
            "is_active",
            "suspension_reason",
            "suspended_at",
            "suspended_by",
        ]
    )

    logger.info(
        "user.suspended",
        extra={
            "user_id": user.pk,
            "actor_id": actor.pk,
            "reason": reason.strip(),
        },
    )

    # NOTIFICATION: delivered by accounts/signals.py's
    # on_user_suspension_state_changed receiver, which fires on the
    # is_suspended state transition (whether triggered by this service or
    # any future code path). Do not duplicate notify() here — would cause
    # duplicate delivery (M8a Phase 3a resolution).
    after_state = {
        "is_suspended": user.is_suspended,
        "is_active": user.is_active,
        "suspension_reason": user.suspension_reason,
    }
    # FR-075: audit trail entry — the signal cannot write this, it has no
    # actor context (M7 signal-vs-service split ADR).
    write_audit_log(
        actor=actor,
        action_type="suspend",
        target=user,
        before_state=before_state,
        after_state=after_state,
    )

    return user


@transaction.atomic
def reactivate_user(*, user, actor):
    """
    Reactivate a previously suspended user account.

    FR-055. Flips BOTH is_suspended (False) AND is_active (True) back —
    this is the paired-flag invariant established as Rule 10. Missing
    either flip would leave the user in an inconsistent state (visible
    as "not suspended" but unable to log in).

    Clears suspension_reason, suspended_at, suspended_by since they no
    longer describe an active state.

    Args:
        user: accounts.User instance to reactivate
        actor: accounts.User (admin) performing the reactivation

    Returns:
        The updated User

    Raises:
        UserNotSuspendedError: user.is_suspended is not True
    """
    if not user.is_suspended:
        raise UserNotSuspendedError()

    before_state = {"is_suspended": user.is_suspended, "is_active": user.is_active}

    user.is_suspended = False
    user.is_active = True  # RULE 10: must flip both back for login to work
    user.suspension_reason = ""
    user.suspended_at = None
    user.suspended_by = None
    user.save(
        update_fields=[
            "is_suspended",
            "is_active",
            "suspension_reason",
            "suspended_at",
            "suspended_by",
        ]
    )

    logger.info(
        "user.reactivated",
        extra={"user_id": user.pk, "actor_id": actor.pk},
    )

    # NOTIFICATION: delivered by the same signal receiver as suspend_user
    # (accounts/signals.py::on_user_suspension_state_changed), differentiated
    # by its "not instance.is_suspended" branch. See suspend_user above.
    after_state = {"is_suspended": user.is_suspended, "is_active": user.is_active}
    # FR-075: audit trail entry.
    write_audit_log(
        actor=actor,
        action_type="reactivate",
        target=user,
        before_state=before_state,
        after_state=after_state,
    )

    return user
