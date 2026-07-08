from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    """
    In-app notification for a user.

    FR-041 (system sends notifications) + FR-042 (in-app read/unread).
    Email delivery handled by notifications/services.py::notify(), which
    sends both an in-app row and an email if the user has one.
    """

    NOTIFICATION_TYPES = [
        # ─── Application-related ─────────────────────────
        ("application.received", "New Application Received"),
        ("application.status_change", "Application Status Changed"),
        ("interview.scheduled", "Interview Scheduled"),
        # ─── Employer approval ───────────────────────────
        ("employer.approved", "Employer Account Approved"),
        ("employer.rejected", "Employer Account Rejected"),
        # ─── Job approval ────────────────────────────────
        ("job.approved", "Job Approved"),
        ("job.rejected", "Job Rejected"),
        ("job.suspended", "Job Suspended"),
        # ─── User moderation ─────────────────────────────
        ("user.suspended", "Account Suspended"),
        ("user.reactivated", "Account Reactivated"),
        # ─── Admin broadcast (M10 Phase 2) ───────────────
        ("admin.announcement", "Admin Announcement"),
        # ─── Contact form (M10) ──────────────────────────
        ("contact.new_message", "New Contact Message"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    related_url = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            # Frequently-filtered: user's unread notifications
            models.Index(fields=["user", "is_read"]),
            # Chronological listing
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            # Rule 10 at the DB layer: is_read and read_at are a paired
            # flag pair — either both set (read) or both unset (unread).
            # mark_read() enforces this in Python; this constraint makes
            # it impossible for any other write path to leave them
            # inconsistent. docs/08 doesn't specify or forbid a check
            # constraint here — additive strengthening.
            models.CheckConstraint(
                check=(
                    (models.Q(is_read=False) & models.Q(read_at__isnull=True))
                    | (models.Q(is_read=True) & models.Q(read_at__isnull=False))
                ),
                name="notification_read_state_consistency",
            ),
        ]

    def __str__(self):
        return f"{self.get_notification_type_display()} → {self.user.username}"

    def mark_read(self):
        """
        Flip is_read and read_at atomically. Rule 10 discipline: state
        transitions requiring multiple flags must flip all of them
        together, and must be tested via observable behavior (unread
        count decreases by 1), not just flag values.

        Idempotent: calling on an already-read notification is a no-op.
        """
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])
