from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.services import suspend_user
from applications.models import Application, Interview
from applications.tests.factories import make_admin, make_application, make_employer, make_job, make_seeker


class JobSeekerDashboardViewTests(TestCase):
    def test_get_returns_200_with_stats_in_context(self):
        """response.context['stats'] present and populated."""
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("stats", response.context)
        self.assertIn("total_applications", response.context["stats"])

    def test_template_shows_profile_completion(self):
        """Rendered HTML contains the profile_completion percentage."""
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertContains(response, f"{seeker.job_seeker_profile.profile_completion}%")

    def test_template_shows_recent_applications(self):
        """Seed 3 apps, verify all 3 job titles appear in rendered HTML."""
        seeker = make_seeker()
        employer = make_employer()
        for title in ["Alpha Role", "Beta Role", "Gamma Role"]:
            make_application(job=make_job(employer=employer, title=title), seeker=seeker)
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertContains(response, "Alpha Role")
        self.assertContains(response, "Beta Role")
        self.assertContains(response, "Gamma Role")

    def test_template_shows_upcoming_interviews_when_present(self):
        seeker = make_seeker()
        employer = make_employer()
        app = make_application(job=make_job(employer=employer, title="Interview Role"), seeker=seeker)
        Interview.objects.create(
            application=app,
            scheduled_at=timezone.now() + timedelta(days=2),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com",
        )
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertContains(response, "Interview Role")

    def test_template_shows_empty_state_when_no_applications(self):
        """Empty-state text must be present."""
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertContains(response, "haven't applied to any jobs")

    def test_status_badges_rendered_via_partial(self):
        """Rendered HTML contains the badge markup from _status_badge.html —
        verifies the {% include %} wiring works end-to-end."""
        seeker = make_seeker()
        make_application(seeker=seeker, status=Application.Status.SHORTLISTED)
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertContains(response, 'class="badge text-bg-primary"')
        self.assertContains(response, "Shortlisted")


class EmployerDashboardViewTests(TestCase):
    def test_get_returns_200_with_stats_in_context(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("stats", response.context)
        self.assertIn("total_jobs", response.context["stats"])

    def test_company_snapshot_rendered(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertContains(response, employer.employer_profile.company.name)

    def test_recent_applicants_shown(self):
        employer = make_employer()
        job = make_job(employer=employer)
        seeker = make_seeker("applicant_shown_seeker")
        make_application(job=job, seeker=seeker)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertContains(response, seeker.username)

    def test_top_performing_jobs_shown_with_counts(self):
        """Rendered HTML contains the applicant_count numbers from the
        annotated queryset — end-to-end verification of the Rule 3 chain."""
        employer = make_employer()
        job = make_job(employer=employer, title="Popular Job")
        for i in range(3):
            make_application(job=job, seeker=make_seeker(f"top_job_seeker_{i}"))
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertContains(response, "Popular Job")
        self.assertContains(response, "3 applicants")


class EmployerPendingViewTests(TestCase):
    def test_pending_page_renders_for_unapproved_employer(self):
        employer = make_employer(with_approved_company=False)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer_pending"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "under review")

    def test_pending_page_has_edit_company_link(self):
        employer = make_employer(with_approved_company=False)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer_pending"))
        self.assertContains(response, reverse("companies:manage"))


class AdminDashboardViewTests(TestCase):
    def test_get_returns_200_with_stats_in_context(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("stats", response.context)
        self.assertIn("total_users", response.context["stats"])

    def test_pending_approvals_sections_rendered(self):
        admin = make_admin()
        unapproved = make_employer("pending_view_employer", with_approved_company=False)
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertContains(response, unapproved.username)

    def test_suspended_users_alert_shown_only_when_nonzero(self):
        """
        Zero suspended -> alert hidden. Non-zero -> alert shown with count.

        Seeded via suspend_user() (Rule 10 discipline), not direct
        is_active=False assignment — the M7 real is_suspended field is
        the source of truth as of Phase 5b's seam swap.
        """
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertNotContains(response, "suspended user")

        victim = make_seeker("suspended_view_user")
        suspend_user(user=victim, actor=admin, reason="test")

        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertContains(response, "1 suspended user account")

    def test_django_admin_link_present(self):
        """
        Django admin link retained per M7 ADR ("kept as advanced fallback,
        demoted"). Django admin remains a legitimate advanced-ops tool for
        admins; the M7 in-app UI is the primary path, but Django admin is
        accessible via a secondary link labeled "Django admin (advanced)".
        See docs/milestones/M7_completion_summary.md, ADR: Django admin
        link retention.
        """
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertContains(response, reverse("admin:index"))
        self.assertContains(response, "Django admin (advanced)")
