"""
Tests for the notifications navbar link + badge (Phase 5b Part A).

Covers:
- Badge visible when unread_notifications_count > 0
- Badge absent when count == 0
- Badge scoped to the requesting user (Rule 9 at query level)
"""

from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import make_seeker
from notifications.services import notify


class NavbarBadgeTests(TestCase):
    def setUp(self):
        self.user = make_seeker()
        self.client.force_login(self.user)

    def test_badge_visible_when_unread_count_positive(self):
        """UX: badge with count renders when the user has unread
        notifications."""
        notify(user=self.user, type="application.received", message="Test")
        response = self.client.get(reverse("dashboard:job_seeker"))
        content = response.content.decode()
        self.assertIn("Notifications", content)
        self.assertIn("text-bg-danger", content)

    def test_badge_absent_when_count_zero(self):
        """Rule 16 (empty state): navbar renders the Notifications link
        but without a badge when count is 0."""
        response = self.client.get(reverse("dashboard:job_seeker"))
        content = response.content.decode()
        self.assertIn("Notifications", content)
        self.assertNotIn("text-bg-danger", content)

    def test_badge_scoped_to_own_user(self):
        """Rule 9 at query level: badge count reflects only the current
        user's unread notifications, not the platform total."""
        other = make_seeker("navbar_other_seeker")
        for i in range(3):
            notify(user=other, type="application.received", message=f"Other {i}")

        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertEqual(response.context["unread_notifications_count"], 0)
