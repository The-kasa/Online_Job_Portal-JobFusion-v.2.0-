"""
Tests for the application-submitted activity log wire-in (Phase 5b B6,
added to applications/signals.py::on_application_saved).
"""

from django.test import TestCase

from applications.tests.factories import make_application
from core.models import ActivityLog


class ApplicationSubmittedActivityLogTests(TestCase):
    def test_activity_logged_on_application_creation(self):
        """FR-073: application.submitted logged when an Application is
        created."""
        count_before = ActivityLog.objects.filter(action="application.submitted").count()

        make_application()

        count_after = ActivityLog.objects.filter(action="application.submitted").count()
        self.assertEqual(count_after, count_before + 1)

    def test_activity_scoped_to_applicant(self):
        """Activity log's user is the applicant (job seeker), not the
        employer."""
        app = make_application()
        entries = ActivityLog.objects.filter(action="application.submitted").order_by(
            "-created_at"
        )
        self.assertEqual(entries.first().user, app.job_seeker.user)

    def test_no_ip_address_captured(self):
        """Rule 8/16: the signal has no request context, so ip_address is
        always None for this wire-in — honoring the pre-existing M5 seam
        rather than wiring fresh in the view (Phase 5b resolution)."""
        make_application()
        entry = ActivityLog.objects.filter(action="application.submitted").latest("created_at")
        self.assertIsNone(entry.ip_address)

    def test_does_not_fire_on_status_update(self):
        """Signal precision: only created=True fires application.submitted
        — a subsequent status-only save must not create a second entry."""
        app = make_application()
        count_after_create = ActivityLog.objects.filter(action="application.submitted").count()

        app.status = "shortlisted"
        app.save(update_fields=["status", "updated_at"])

        count_after_update = ActivityLog.objects.filter(action="application.submitted").count()
        self.assertEqual(count_after_update, count_after_create)
