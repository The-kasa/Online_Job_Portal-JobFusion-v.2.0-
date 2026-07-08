"""
Tests for notifications.models.Notification.

Covers:
- Rule 10: mark_read atomicity of is_read + read_at
- Rule 10 at DB layer: check constraint rejection of inconsistent state
- __str__ representation
- Default state (unread on creation)
"""

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from applications.tests.factories import make_seeker
from notifications.models import Notification


class NotificationModelTests(TestCase):
    def setUp(self):
        self.user = make_seeker()

    def test_default_state_is_unread(self):
        """FR-042: newly created notifications are unread with no read_at timestamp."""
        n = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="Test message",
        )
        self.assertFalse(n.is_read)
        self.assertIsNone(n.read_at)

    def test_mark_read_flips_both_flags_atomically(self):
        """
        Rule 10: is_read and read_at flipped together.

        Canonical observable behavior: after mark_read(), is_read is True
        AND read_at is populated with a timestamp bounded by "now".
        """
        n = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="Test",
        )
        self.assertFalse(n.is_read)
        self.assertIsNone(n.read_at)

        before = timezone.now()
        n.mark_read()
        after = timezone.now()

        n.refresh_from_db()
        self.assertTrue(n.is_read)
        self.assertIsNotNone(n.read_at)
        self.assertLessEqual(before, n.read_at)
        self.assertLessEqual(n.read_at, after)

    def test_mark_read_is_idempotent(self):
        """Rule 10: calling mark_read on an already-read notification is a
        no-op — read_at is not overwritten with a newer timestamp."""
        n = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="Test",
        )
        n.mark_read()
        first_read_at = n.read_at

        n.mark_read()
        n.refresh_from_db()
        self.assertEqual(n.read_at, first_read_at)

    def test_db_check_constraint_rejects_is_read_true_read_at_none(self):
        """Rule 10 at DB layer: check constraint enforces is_read + read_at
        consistency. is_read=True with read_at=None raises IntegrityError."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Notification.objects.create(
                    user=self.user,
                    notification_type="application.received",
                    message="Invalid state",
                    is_read=True,
                    read_at=None,
                )

    def test_db_check_constraint_rejects_is_read_false_read_at_set(self):
        """Rule 10 at DB layer: reverse case — is_read=False with a
        populated read_at is also inconsistent."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Notification.objects.create(
                    user=self.user,
                    notification_type="application.received",
                    message="Invalid state",
                    is_read=False,
                    read_at=timezone.now(),
                )

    def test_str_representation(self):
        """__str__ format: "<type_display> → <username>"."""
        n = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="Test",
        )
        self.assertIn(self.user.username, str(n))
        self.assertIn("New Application Received", str(n))

    def test_related_url_blank_by_default(self):
        """Rule 16: related_url is blank by default. Templates guard this
        via {% if notification.related_url %}."""
        n = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="Test",
        )
        self.assertEqual(n.related_url, "")

    def test_ordering_by_created_at_descending(self):
        """Meta.ordering: newest first — FR-042 UX invariant."""
        n1 = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="First",
        )
        n2 = Notification.objects.create(
            user=self.user,
            notification_type="application.received",
            message="Second",
        )
        notifs = list(Notification.objects.filter(user=self.user))
        self.assertEqual(notifs[0].pk, n2.pk)
        self.assertEqual(notifs[1].pk, n1.pk)
