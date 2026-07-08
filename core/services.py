"""
Services for the core app.

Currently covers:
  - log_activity: FR-073 (user activity logging)
  - write_audit_log: FR-075 (admin moderation audit trail with
    before/after state)

Distinction (per Rule 12):
  ActivityLog captures "this user did something" (user's own view of
  their activity).
  AuditLog captures "this admin moderated something" (with actor +
  before/after state for compliance/investigation).
  They are DELIBERATELY separate models with separate service
  functions — do NOT merge them.

Both functions are single-row writes without cross-row invariants, so
neither uses @transaction.atomic. If a future caller needs an atomic
write across multiple audit entries (bulk moderation?), the caller
wraps the loop, not the service.

Signal-vs-service split (per M7 signal-vs-service ADR):
  These services are called from other services (accounts/services.py,
  jobs/services.py, dashboard views) where the actor is in scope.
  Signals cannot call write_audit_log because signals lose actor
  context. Notifications go via signals (recipient is derivable from
  the model); audit goes via services (actor is not derivable).
"""

import logging

from core.models import ActivityLog, AuditLog

logger = logging.getLogger(__name__)


def log_activity(*, user, action, description="", ip_address=None):
    """
    Record a user activity entry.

    FR-073.

    Args:
        user: accounts.User whose activity is being logged
        action: one of ActivityLog.ACTION_CHOICES first-tuple values
        description: optional str with additional context
        ip_address: optional str (from request.META.get('REMOTE_ADDR'))

    Returns:
        The created ActivityLog instance
    """
    entry = ActivityLog.objects.create(
        user=user,
        action=action,
        description=description,
        ip_address=ip_address,
    )
    logger.info(
        "activity.logged",
        extra={"activity_log_id": entry.pk, "user_id": user.pk, "action": action},
    )
    return entry


def write_audit_log(*, actor, action_type, target, before_state, after_state):
    """
    Record an admin moderation action with before/after state.

    FR-075.

    Target reference is stored as plain model_name + object_id per
    docs/08's spec (NO GenericForeignKey). This means the target
    cannot be dereferenced via ORM directly — audit consumers look up
    by (model_name, object_id) if they need to fetch the actual object.

    Args:
        actor: accounts.User (admin) performing the action; may
               technically be None only for system-initiated actions
               (currently no such caller exists)
        action_type: one of AuditLog.ACTION_TYPE_CHOICES first-tuple
                     values
        target: the model instance being moderated (used to extract
                model_name and object_id — NOT stored directly)
        before_state: dict describing the target's state before the
                      action. Free-form; audit consumers can inspect.
                      Any contextual metadata (rejection reason,
                      suspension reason, etc.) also goes here or in
                      after_state, since docs/08 doesn't include a
                      separate metadata field.
        after_state: dict describing the target's state after the
                     action

    Returns:
        The created AuditLog instance
    """
    model_name = target.__class__.__name__
    object_id = target.pk

    entry = AuditLog.objects.create(
        actor=actor,
        action_type=action_type,
        model_name=model_name,
        object_id=object_id,
        before_state=before_state,
        after_state=after_state,
    )
    logger.info(
        "audit.written",
        extra={
            "audit_log_id": entry.pk,
            "actor_id": actor.pk if actor else None,
            "action_type": action_type,
            "target_model": model_name,
            "target_id": object_id,
        },
    )
    return entry
