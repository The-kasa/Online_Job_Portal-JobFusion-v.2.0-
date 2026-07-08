"""
Signal handlers for the applications app.

Currently STUB-ONLY: handlers log via the standard logger and mark future
integration points with TODO(M8) comments. This is deliberate — wiring the
signal handlers now means the notification/audit integration in M8 is a
localized change here, not a hunt across the codebase.

DESIGN NOTE — why signals are used for logging/notification, not for actor tracking

Django signals do NOT carry request context. They know WHAT changed but not
WHO changed it or WHAT the old value was. That's fine for:
  - Logging that something happened (this M5 stub)
  - Sending user-facing notifications (M8) — the recipient is derivable from
    the model, not the request

But signals are the WRONG place for:
  - Audit trail entries that need actor + before/after state (M8's AuditLog)
  - Any side effect that depends on the request user

For AuditLog (M8 FR-075/076), the audit write must happen in the SERVICE
function (services.change_application_status has actor in its signature),
not in the signal. That's why services.py already has:
    # TODO: M8 — write ActivityLog entry (actor, action=..., ...)

Signals + services split cleanly:
  - Signals = "notify + log-that-it-happened" (side effects reachable from the model alone)
  - Services = "audit + actor-scoped write" (side effects requiring request context)

This split is intentional and matches the architecture doc's rule that signals
handle "automatic side effects that are easy to forget otherwise" while services
handle "multi-step business logic."
"""

import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from applications.models import Application, Interview
from core.services import log_activity

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Application)
def on_application_saved(sender, instance, created, update_fields, **kwargs):
    """
    Fired after any Application save.

    - created=True → new application submitted (FR-030)
    - update_fields containing 'status' → status transition (FR-034)
    """
    if created:
        logger.info(
            "signal:application.created",
            extra={
                "application_id": instance.pk,
                "job_id": instance.job_id,
                "job_seeker_id": instance.job_seeker_id,
            },
        )
        # TODO(M8): notifications.services.notify(
        #     user=instance.job.company.employer_profile.user,
        #     type='application.received',
        #     message=f"New application from {instance.job_seeker.user.get_full_name()}",
        #     related_url=instance.get_employer_url(),
        # )
        # FR-073. No ip_address — signals don't carry request context
        # (see module docstring); Phase 5b resolution: honor this
        # pre-existing seam rather than wiring fresh in the view.
        log_activity(
            user=instance.job_seeker.user,
            action="application.submitted",
            description=instance.job.title,
        )
        return

    # For updates, only fire when 'status' is in update_fields.
    # We rely on services.change_application_status() passing
    # update_fields=['status', 'updated_at'] rather than doing a broader
    # save — this keeps the signal precise.
    if update_fields and "status" in update_fields:
        logger.info(
            "signal:application.status_changed",
            extra={
                "application_id": instance.pk,
                "new_status": instance.status,
            },
        )
        # TODO(M8): notifications.services.notify(
        #     user=instance.job_seeker.user,
        #     type='application.status_change',
        #     message=f"Your application for '{instance.job.title}' is now: {instance.get_status_display()}",
        #     related_url=instance.get_absolute_url(),
        # )
        # TODO(M8): core.services.log_activity(
        #     user=<actor from thread-local or explicit>,  # NOTE: signal loses actor context
        #     action='application.status_change',
        #     target=instance,
        #     before={'status': <old>},  # NOTE: also lost in signal — see design note above
        #     after={'status': instance.status},
        # )


@receiver(post_save, sender=Interview)
def on_interview_saved(sender, instance, created, **kwargs):
    """
    Fired after any Interview save. In M5, only creation is logged;
    reschedule/cancel become meaningful in M8.
    """
    if created:
        logger.info(
            "signal:interview.scheduled",
            extra={
                "interview_id": instance.pk,
                "application_id": instance.application_id,
                "scheduled_at": instance.scheduled_at.isoformat(),
            },
        )
        # TODO(M8): notifications.services.notify(
        #     user=instance.application.job_seeker.user,
        #     type='interview.scheduled',
        #     message=f"Interview scheduled for '{instance.application.job.title}' "
        #             f"on {instance.scheduled_at:%Y-%m-%d %H:%M}",
        #     related_url=instance.application.get_absolute_url(),
        # )
