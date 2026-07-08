"""
Services for the notifications app.

FR-041 (system sends notifications) — notify()
FR-042 (in-app read/unread indicator) — count_unread()

Delivery model:
  In-app: canonical, always written (primary guarantee).
  Email: best-effort, sent synchronously via django.core.mail.send_mail
         when the user has an email address AND the
         SEND_NOTIFICATION_EMAILS setting is truthy. Email failures
         are logged but do not propagate — the in-app notification
         remains the guaranteed delivery.

Async email queue is a M9 concern. M8a sends synchronously.

Notification-preferences UI (user opting into/out of specific types)
is out of scope for M8a. All users receive all notification types.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail

from notifications.models import Notification

logger = logging.getLogger(__name__)


def notify(*, user, type, message, related_url=""):
    """
    Send a notification to a user via all configured delivery channels.

    FR-041.

    Currently:
      - Always: creates a Notification row (in-app inbox)
      - Optionally: sends an email if user has an email address and
        SEND_NOTIFICATION_EMAILS is truthy in settings

    Args:
        user: accounts.User instance (recipient)
        type: one of Notification.NOTIFICATION_TYPES first-tuple values
        message: str, notification body (visible in inbox + email body)
        related_url: optional str, URL to link to from the inbox card
                     (typically a relative path like '/applications/123/';
                     the email body presents it as plain text)

    Returns:
        The created Notification instance
    """
    # 1. In-app (primary guarantee)
    notification = Notification.objects.create(
        user=user,
        notification_type=type,
        message=message,
        related_url=related_url,
    )
    logger.info(
        "notification.created",
        extra={
            "notification_id": notification.pk,
            "user_id": user.pk,
            "type": type,
        },
    )

    # 2. Email (best-effort)
    should_send_email = getattr(user, "email", None) and getattr(
        settings, "SEND_NOTIFICATION_EMAILS", True
    )
    if should_send_email:
        _send_notification_email(notification, user)

    return notification


def count_unread(*, user):
    """
    Return the number of unread notifications for a user.

    Used by the navbar bell badge (via
    dashboard/context_processors.py::notifications_context) and
    anywhere else that needs the count.

    Args:
        user: accounts.User instance OR AnonymousUser

    Returns:
        int (0 for anonymous users)
    """
    if not user.is_authenticated:
        return 0
    return Notification.objects.filter(user=user, is_read=False).count()


# ─── Private helpers ─────────────────────────────────────


def _send_notification_email(notification, user):
    """
    Send the notification's email variant. Best-effort — logs and
    continues on failure.

    Kept private (leading underscore) because email delivery is an
    implementation detail of notify(). If an external consumer needs
    email-only delivery, expose a new public function then.
    """
    subject = f"[Job Portal] {notification.get_notification_type_display()}"
    body = _build_email_body(notification)

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com"),
            recipient_list=[user.email],
            fail_silently=False,  # raise so we can log, then swallow
        )
        logger.info(
            "notification.email_sent",
            extra={"notification_id": notification.pk, "recipient": user.email},
        )
    except Exception as exc:
        # Log and continue — in-app notification is the primary guarantee.
        logger.warning(
            "notification.email_send_failed",
            extra={
                "notification_id": notification.pk,
                "user_id": user.pk,
                "recipient": user.email,
                "error": str(exc),
            },
        )


def _build_email_body(notification):
    """
    Compose the plain-text email body for a notification.

    Simple format for M8a:
      <message>

      View: <related_url> (if present)

      —
      Job Portal

    HTML email templates are a M9 polish concern.
    """
    lines = [notification.message]
    if notification.related_url:
        lines.append("")
        lines.append(f"View: {notification.related_url}")
    lines.append("")
    lines.append("—")
    lines.append("Job Portal")
    return "\n".join(lines)
