"""
Tests for notifications.services (notify + count_unread).

Covers:
- notify() creates an in-app Notification row
- notify() sends an email when user has email and setting is truthy
- notify() short-circuits email when SEND_NOTIFICATION_EMAILS is False
- notify() logs and continues on email failure (best-effort delivery)
- count_unread() short-circuits to 0 for anonymous users
- count_unread() returns correct count for authenticated users with a
  mix of read/unread notifications
"""

from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core import mail
from django.test import TestCase, override_settings

from applications.tests.factories import make_seeker
from notifications.models import Notification
from notifications.services import count_unread, notify


class NotifyServiceTests(TestCase):
    def setUp(self):
        self.user = make_seeker()
        mail.outbox = []

    def test_notify_creates_in_app_notification(self):
        """FR-041: notify() writes a Notification row for the user."""
        n = notify(
            user=self.user,
            type="application.received",
            message="Test message",
            related_url="/jobs/",
        )

        self.assertIsInstance(n, Notification)
        self.assertEqual(n.user, self.user)
        self.assertEqual(n.notification_type, "application.received")
        self.assertEqual(n.message, "Test message")
        self.assertEqual(n.related_url, "/jobs/")
        self.assertFalse(n.is_read)

    @override_settings(SEND_NOTIFICATION_EMAILS=True)
    def test_notify_sends_email_when_setting_truthy(self):
        """FR-041: notify() dispatches an email when the user has an email
        AND SEND_NOTIFICATION_EMAILS is truthy."""
        notify(user=self.user, type="application.received", message="Test email body")

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertIn("[Job Portal]", email.subject)
        self.assertIn(self.user.email, email.to)
        self.assertIn("Test email body", email.body)

    @override_settings(SEND_NOTIFICATION_EMAILS=False)
    def test_notify_skips_email_when_setting_falsy(self):
        """SEND_NOTIFICATION_EMAILS=False: notify() still creates the
        in-app Notification row but skips email dispatch."""
        n = notify(user=self.user, type="application.received", message="Test")

        self.assertIsNotNone(n)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(SEND_NOTIFICATION_EMAILS=True)
    def test_notify_skips_email_when_user_has_no_email(self):
        """Rule 16: user without an email — in-app notification still
        succeeds, email delivery skipped without error."""
        self.user.email = ""
        self.user.save()

        n = notify(user=self.user, type="application.received", message="Test")

        self.assertIsNotNone(n)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(SEND_NOTIFICATION_EMAILS=True)
    def test_notify_email_failure_is_best_effort(self):
        """Email delivery is best-effort. If send_mail raises, the in-app
        notification is still created and no exception propagates."""
        with patch("notifications.services.send_mail", side_effect=Exception("SMTP unreachable")):
            n = notify(user=self.user, type="application.received", message="Test")

        self.assertIsNotNone(n)
        self.assertEqual(len(mail.outbox), 0)


class CountUnreadServiceTests(TestCase):
    def setUp(self):
        self.user = make_seeker()

    def test_anonymous_user_returns_zero_with_no_queries(self):
        """
        Rule 6: count_unread short-circuits for anonymous users.

        Bound: 0
        Breakdown: `if not user.is_authenticated: return 0` — pure
        Python, no ORM access.
        """
        anon = AnonymousUser()
        with self.assertNumQueries(0):
            result = count_unread(user=anon)
        self.assertEqual(result, 0)

    def test_authenticated_user_zero_unread(self):
        """Fresh user with no notifications: count is 0."""
        result = count_unread(user=self.user)
        self.assertEqual(result, 0)

    def test_authenticated_user_counts_unread_only(self):
        """Count reflects unread notifications only; read ones excluded."""
        for i in range(3):
            Notification.objects.create(
                user=self.user,
                notification_type="application.received",
                message=f"Unread {i}",
            )
        for i in range(2):
            n = Notification.objects.create(
                user=self.user,
                notification_type="application.received",
                message=f"Read {i}",
            )
            n.mark_read()

        self.assertEqual(count_unread(user=self.user), 3)

    def test_authenticated_user_excludes_other_users_notifications(self):
        """Count is scoped to the querying user — others' notifications
        are not counted."""
        other = make_seeker("count_unread_other_seeker")
        Notification.objects.create(
            user=other,
            notification_type="application.received",
            message="Not mine",
        )

        self.assertEqual(count_unread(user=self.user), 0)

    def test_single_query_for_authenticated(self):
        """
        Rule 6: exactly 1 query for authenticated users.

        Bound: 1
        Breakdown: single indexed COUNT query using the (user, is_read)
        composite index from Phase 1.
        """
        with self.assertNumQueries(1):
            count_unread(user=self.user)
