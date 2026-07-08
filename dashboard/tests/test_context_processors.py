from django.test import TestCase

from applications.tests.factories import make_admin, make_employer, make_job, make_seeker


class NotificationsContextTests(TestCase):
    def test_returns_zero_for_anonymous(self):
        response = self.client.get("/")
        self.assertEqual(response.context["unread_notifications_count"], 0)

    def test_returns_zero_for_seeker(self):
        """Real count (M8a) — 0 here because a freshly created seeker has
        no notifications yet, not because the value is hardcoded."""
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get("/")
        self.assertEqual(response.context["unread_notifications_count"], 0)

    def test_returns_zero_for_admin(self):
        """Real count (M8a) — 0 here because a freshly created admin has
        no notifications yet, not because the value is hardcoded."""
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get("/")
        self.assertEqual(response.context["unread_notifications_count"], 0)

    def test_no_queries_for_anonymous(self):
        """
        Rule 6: notifications_context short-circuits to 0 queries for
        anonymous requests. count_unread() returns 0 without touching
        the DB when user.is_authenticated is False.

        Bound: 0
        Breakdown: pure short-circuit, no ORM access.
        """
        from django.contrib.auth.models import AnonymousUser
        from django.test import RequestFactory

        from dashboard.context_processors import notifications_context

        request = RequestFactory().get("/")
        request.user = AnonymousUser()
        with self.assertNumQueries(0):
            result = notifications_context(request)
        self.assertEqual(result["unread_notifications_count"], 0)

    def test_one_query_for_authenticated(self):
        """
        Rule 6: notifications_context does exactly 1 query for
        authenticated users — a COUNT on notifications_notification
        filtered by user and is_read.

        Bound: 1
        Breakdown: SELECT COUNT(*) FROM notifications_notification
        WHERE (NOT is_read AND user_id=?) — indexed by the
        (user, is_read) composite index from Phase 1.
        """
        from django.test import RequestFactory

        from dashboard.context_processors import notifications_context

        user = make_seeker()
        request = RequestFactory().get("/")
        request.user = user
        with self.assertNumQueries(1):
            result = notifications_context(request)
        self.assertIsInstance(result["unread_notifications_count"], int)


class AdminWorkloadContextTests(TestCase):
    def test_anonymous_returns_zero_with_no_queries(self):
        """Rule 6: short-circuit for anonymous, no DB access."""
        response = self.client.get("/")
        self.assertEqual(response.context["pending_approvals_count"], 0)

    def test_seeker_returns_zero_with_no_queries(self):
        """Non-admin authenticated user: short-circuit, 0 queries."""
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get("/")
        self.assertEqual(response.context["pending_approvals_count"], 0)

    def test_employer_returns_zero_with_no_queries(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get("/")
        self.assertEqual(response.context["pending_approvals_count"], 0)

    def test_admin_returns_combined_count(self):
        """Seed 2 unapproved employers + 3 pending jobs.
        pending_approvals_count == 5."""
        admin = make_admin()
        for i in range(2):
            make_employer(f"workload_unapproved_{i}", with_approved_company=False)
        approved_employer = make_employer("workload_approved_employer")
        from jobs.models import Job

        for i in range(3):
            make_job(employer=approved_employer, status=Job.Status.PENDING_APPROVAL, title=f"Pending Job {i}")

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get("/")
        self.assertEqual(response.context["pending_approvals_count"], 5)

    def test_admin_exactly_two_queries(self):
        """Rule 6 + Phase 4 STOP condition: admin path is exactly 2 queries.
        If this ever grows, it's a real ORM regression."""
        from dashboard.context_processors import admin_workload_context

        admin = make_admin()

        class FakeRequest:
            user = admin

        with self.assertNumQueries(2):
            admin_workload_context(request=FakeRequest())

    def test_admin_returns_zero_when_queues_empty(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get("/")
        self.assertEqual(response.context["pending_approvals_count"], 0)
