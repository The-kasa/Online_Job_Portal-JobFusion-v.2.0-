"""
Tests for accounts.signals login receiver (Phase 5b B1).

Covers:
- log_user_login fires on the user_logged_in signal
- ip_address extracted from request.META.REMOTE_ADDR
- ip_address is None when META has no REMOTE_ADDR (e.g., Client.login())
"""

from django.contrib.auth.signals import user_logged_in
from django.test import RequestFactory, TestCase

from applications.tests.factories import make_seeker
from core.models import ActivityLog


class LoginSignalTests(TestCase):
    def test_login_signal_creates_activity_log(self):
        """Login via the user_logged_in signal creates a user.login
        ActivityLog entry."""
        user = make_seeker()
        self.client.force_login(user)

        entries = ActivityLog.objects.filter(user=user, action="user.login")
        self.assertEqual(entries.count(), 1)

    def test_login_signal_captures_ip_from_request(self):
        """
        Rule 16: when request.META has REMOTE_ADDR, ip_address is
        captured. Client.login()/force_login() use a fake request
        without REMOTE_ADDR, so this test fires the signal directly
        with a real request to verify the capture path.
        """
        user = make_seeker()
        rf = RequestFactory()
        request = rf.post("/", REMOTE_ADDR="192.168.1.100")

        user_logged_in.send(sender=user.__class__, request=request, user=user)

        entries = ActivityLog.objects.filter(user=user, action="user.login")
        latest = entries.order_by("-created_at").first()
        self.assertEqual(latest.ip_address, "192.168.1.100")

    def test_login_signal_null_ip_when_no_remote_addr(self):
        """Rule 16: when the request has no REMOTE_ADDR (as with
        force_login()), ip_address is None — the receiver handles this
        gracefully rather than raising."""
        user = make_seeker()
        self.client.force_login(user)

        entries = ActivityLog.objects.filter(user=user, action="user.login")
        latest = entries.order_by("-created_at").first()
        self.assertIsNone(latest.ip_address)

    def test_login_signal_fires_exactly_once_per_login(self):
        """
        Exception 4 guard: the receiver must not fire more than once per
        login event (would indicate a duplicate signal registration).
        """
        user = make_seeker()
        self.client.force_login(user)

        entries = ActivityLog.objects.filter(user=user, action="user.login")
        self.assertEqual(entries.count(), 1)
