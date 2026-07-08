"""
Signal handlers for the accounts app.

The suspension receiver below logs via the standard logger and (as of
M8a Phase 3b) calls notifications.services.notify() on both the
suspended and reactivated branches.

DESIGN NOTE — why suspension logging is a signal, not part of the service

accounts/services.py::suspend_user and reactivate_user already log via
logger.info() with actor + reason — that's the authoritative log entry
for "who did this and why." Django signals do NOT carry that context;
they only know WHAT changed. So this signal is deliberately narrower:
it exists as the M8 integration point for notifications (the recipient
is derivable from the model instance alone, no request context needed),
not as a second audit trail. Actor-scoped writes stay in the service
layer (Rule 8/9 discipline carried from M5/M6).
"""

import logging

from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import EmployerProfile, JobSeekerProfile, User
from core.services import log_activity
from notifications.services import notify

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_role_profile(sender, instance, created, **kwargs):
    """Auto-create the role-specific profile the moment a User is created.

    Keeping this automatic (rather than requiring a second form step) means
    every user always has exactly one matching profile row, which every other
    app can rely on without null-checking.
    """
    if not created:
        return
    if instance.role == User.Role.JOB_SEEKER:
        JobSeekerProfile.objects.get_or_create(user=instance)
    elif instance.role == User.Role.EMPLOYER:
        EmployerProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=User)
def on_user_suspension_state_changed(sender, instance, created, update_fields, **kwargs):
    """
    Fired after any User save. Logs suspension state changes and
    delivers the user-facing notification (FR-041) via notify().

    Only fires when update_fields contains 'is_suspended' — the M7 services
    (accounts/services.py::suspend_user, reactivate_user) pass update_fields
    explicitly, so this signal is precise: it fires on real suspension state
    changes, not on unrelated User saves (email updates, password changes,
    profile completion recalcs, etc.).

    Skips creation (created=True) — new users are never suspended at
    creation time.
    """
    if created:
        return

    if not update_fields or "is_suspended" not in update_fields:
        return

    if instance.is_suspended:
        logger.info(
            "signal:user.suspended",
            extra={
                "user_id": instance.pk,
                "username": instance.username,
                # Note: suspended_by/at/reason are captured in the service
                # layer's logger.info call (accounts/services.py). This
                # signal is deliberately narrower to avoid duplicate log
                # entries — the service has more context.
            },
        )
        # Email is the only channel that actually reaches a suspended user
        # (they cannot log in to see the in-app inbox). related_url is
        # empty for the same reason — there's nothing to link to.
        notify(
            user=instance,
            type="user.suspended",
            message=f"Your account has been suspended. Reason: {instance.suspension_reason}",
            related_url="",
        )
    else:
        logger.info(
            "signal:user.reactivated",
            extra={
                "user_id": instance.pk,
                "username": instance.username,
            },
        )
        notify(
            user=instance,
            type="user.reactivated",
            message="Your account has been reactivated. You can log in again.",
            related_url="/dashboard/",
        )


# ═══════════════════════════════════════════════════════════════
# M8a Phase 5b — Activity log wiring (FR-073)
# ═══════════════════════════════════════════════════════════════


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """
    Log user.login activity on successful authentication.

    Fires from django.contrib.auth.signals.user_logged_in, which covers
    every login path (form login, "remember me", any future auto-login
    flow) — Rule 8: use the general seam, not a view-specific one.
    """
    ip_address = None
    if request is not None:
        ip_address = request.META.get("REMOTE_ADDR")

    log_activity(user=user, action="user.login", ip_address=ip_address)
