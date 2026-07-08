"""
Tests for notifications.views.

Covers:
- Permission matrix for each view — LoginRequiredMixin only, no role
  gate (any authenticated user manages their own inbox)
- Rule 10 at view level: MarkNotificationReadView calls mark_read()
- Rule 14: NotificationListView resolves the explicit template
- Rule 16: mark-read redirect handles both populated and empty
  related_url
- Rule 6: NotificationListView query bound with documented breakdown
- Cross-user query-level authorization (Phase 4a discipline)
"""

from django.test import Client, TestCase
from django.urls import reverse

from applications.tests.factories import make_admin, make_employer, make_seeker
from notifications.models import Notification
from notifications.services import notify


class NotificationListViewPermissionTests(TestCase):
    """NotificationListView is LoginRequiredMixin-only — any
    authenticated user views their own inbox, no role gate."""

    def setUp(self):
        self.url = reverse("notifications:list")
        self.seeker = make_seeker()
        self.employer = make_employer()
        self.admin = make_admin()

    def test_anonymous_redirects_to_login(self):
        c = Client()
        response = c.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_seeker_gets_200(self):
        c = Client()
        c.force_login(self.seeker)
        response = c.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_employer_gets_200(self):
        c = Client()
        c.force_login(self.employer)
        response = c.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_admin_gets_200(self):
        c = Client()
        c.force_login(self.admin)
        response = c.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_200(self):
        """
        Unlike M7's admin URLs (AdminRequiredMixin), NotificationListView
        has no role gate at all — every authenticated user, including a
        superuser without role='admin', can view their own inbox.
        """
        superuser = make_seeker("notif_perm_superuser")
        superuser.is_superuser = True
        superuser.save()

        c = Client()
        c.force_login(superuser)
        response = c.get(self.url)
        self.assertEqual(response.status_code, 200)


class NotificationListViewIntegrationTests(TestCase):
    def setUp(self):
        self.url = reverse("notifications:list")
        self.user = make_seeker()
        self.client.force_login(self.user)

    def test_own_notifications_only(self):
        """FR-042 + Rule 9 at query level: user sees only their own
        notifications."""
        for i in range(3):
            notify(user=self.user, type="application.received", message=f"Mine {i}")

        other = make_seeker("notif_int_other_seeker")
        notify(user=other, type="application.received", message="Not mine")

        response = self.client.get(self.url)
        self.assertContains(response, "Mine 0")
        self.assertContains(response, "Mine 1")
        self.assertContains(response, "Mine 2")
        self.assertNotContains(response, "Not mine")

    def test_empty_state_renders_when_no_notifications(self):
        """Rule 16: plain-language empty state visible when user has no
        notifications."""
        response = self.client.get(self.url)
        self.assertContains(response, "You have no notifications yet")

    def test_rule_14_explicit_template_resolves(self):
        """Rule 14: NotificationListView resolves the explicit template,
        not an implicit fallback."""
        response = self.client.get(self.url)
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "notifications/list.html")
        self.assertNotIn("notifications/notification_list.html", template_names)

    def test_unread_notifications_show_new_badge(self):
        notify(user=self.user, type="application.received", message="Unread test")
        response = self.client.get(self.url)
        self.assertContains(response, "New")

    def test_pagination_via_paginate_by(self):
        """NFR-PERF-02: notifications paginate at 20 per page."""
        for i in range(25):
            notify(user=self.user, type="application.received", message=f"Notification {i}")
        response = self.client.get(self.url)
        self.assertEqual(len(response.context["notifications"]), 20)

    def test_query_count_bounded(self):
        """
        Rule 6: NotificationListView query count is bounded and stable
        under scale.

        Bound: 8
        Breakdown: 1 session load + 1 auth user load + 1 pagination
        COUNT(*) on the view's own queryset + 1 notifications_context
        count_unread() (M8a Phase 3b — runs on every authenticated page
        render via the navbar) + 1 paginated slice SELECT + 3 for the
        test client's session-save SAVEPOINT/UPDATE/RELEASE trio. Seeded
        10 notifications; the number that matters is that it stays
        constant as data grows, not the literal value.
        """
        for i in range(10):
            notify(user=self.user, type="application.received", message=f"Test {i}")

        with self.assertNumQueries(8):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)


class MarkNotificationReadViewPermissionTests(TestCase):
    def setUp(self):
        self.user = make_seeker()
        self.notif = notify(user=self.user, type="application.received", message="Test")
        self.url = reverse("notifications:read", kwargs={"pk": self.notif.pk})

    def test_anonymous_redirects_to_login(self):
        c = Client()
        response = c.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_get_returns_405(self):
        """Method restriction: POST-only view, GET returns 405."""
        c = Client()
        c.force_login(self.user)
        response = c.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_cross_user_returns_404(self):
        """Rule 9 at query level: another user's notification appears as
        404 (not 403). Users cannot enumerate other users' data."""
        other = make_seeker("notif_cross_user")
        c = Client()
        c.force_login(other)
        response = c.post(self.url)
        self.assertEqual(response.status_code, 404)

        self.notif.refresh_from_db()
        self.assertFalse(self.notif.is_read)


class MarkNotificationReadViewIntegrationTests(TestCase):
    def setUp(self):
        self.user = make_seeker()
        self.client.force_login(self.user)

    def test_marks_notification_read_atomically(self):
        """Rule 10 verified through the view: POST to mark-read flips
        both is_read and read_at."""
        n = notify(user=self.user, type="application.received", message="Test", related_url="")
        self.assertFalse(n.is_read)
        self.assertIsNone(n.read_at)

        url = reverse("notifications:read", kwargs={"pk": n.pk})
        self.client.post(url)

        n.refresh_from_db()
        self.assertTrue(n.is_read)
        self.assertIsNotNone(n.read_at)

    def test_redirects_to_related_url_when_set(self):
        """UX: when notification has a related_url, mark-read redirects
        there — turns "click badge -> read + navigate" into one step."""
        n = notify(
            user=self.user, type="application.received", message="Test", related_url="/jobs/"
        )
        url = reverse("notifications:read", kwargs={"pk": n.pk})
        response = self.client.post(url)
        self.assertRedirects(response, "/jobs/", fetch_redirect_response=False)

    def test_redirects_to_inbox_when_related_url_empty(self):
        """Rule 16: empty related_url — redirect falls back to the inbox
        rather than nowhere."""
        n = notify(user=self.user, type="application.received", message="Test", related_url="")
        url = reverse("notifications:read", kwargs={"pk": n.pk})
        response = self.client.post(url)
        self.assertRedirects(response, reverse("notifications:list"))


class MarkAllReadViewTests(TestCase):
    def setUp(self):
        self.user = make_seeker()
        self.url = reverse("notifications:read_all")

    def test_anonymous_redirects_to_login(self):
        c = Client()
        response = c.post(self.url)
        self.assertEqual(response.status_code, 302)

    def test_get_returns_405(self):
        c = Client()
        c.force_login(self.user)
        response = c.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_marks_all_unread_as_read(self):
        """Bulk .update(): one query marks all of the user's unread
        notifications as read."""
        for i in range(5):
            notify(user=self.user, type="application.received", message=f"Unread {i}")
        for i in range(2):
            n = notify(user=self.user, type="application.received", message=f"Read {i}")
            n.mark_read()

        c = Client()
        c.force_login(self.user)
        c.post(self.url)

        still_unread = Notification.objects.filter(user=self.user, is_read=False).count()
        self.assertEqual(still_unread, 0)

    def test_does_not_touch_other_users(self):
        """Rule 9 at query level: bulk update scoped to the requesting
        user only."""
        other = make_seeker("markall_other_seeker")
        other_notif = notify(user=other, type="application.received", message="Other")

        c = Client()
        c.force_login(self.user)
        c.post(self.url)

        other_notif.refresh_from_db()
        self.assertFalse(other_notif.is_read)
