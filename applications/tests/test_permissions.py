from django.test import TestCase
from django.urls import reverse

from applications.models import Application
from applications.tests.factories import make_application, make_employer, make_job, make_seeker


class ApplicationOwnerPermissionTests(TestCase):
    def setUp(self):
        self.seeker = make_seeker()
        self.application = make_application(seeker=self.seeker)

    def test_seeker_can_view_own_application(self):
        """200 — happy path."""
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 200)

    def test_seeker_cannot_view_other_seekers_application(self):
        """403 — data leak prevention (authenticated wrong-owner)."""
        other = make_seeker("other_seeker")
        self.client.login(username=other.username, password="Pass1234!")
        response = self.client.get(reverse("applications:detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 403)

    def test_employer_cannot_access_seeker_detail_url(self):
        """403 — wrong role for a seeker-only URL."""
        employer = make_employer("unrelated_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        """302 to login, not 403 (unauthenticated users get redirected)."""
        response = self.client.get(reverse("applications:detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)


class JobOwnerPermissionTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer)
        self.application = make_application(job=self.job)

    def test_employer_can_view_own_job_applicants(self):
        """200 — happy path."""
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:job_applicants", args=[self.job.slug]))
        self.assertEqual(response.status_code, 200)

    def test_employer_cannot_view_other_employers_applicants(self):
        """403 — cross-employer data leak prevention."""
        other_employer = make_employer("other_employer")
        self.client.login(username=other_employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:job_applicants", args=[self.job.slug]))
        self.assertEqual(response.status_code, 403)

    def test_seeker_cannot_access_employer_urls(self):
        """403 — wrong role for an employer-only URL."""
        seeker = make_seeker("unrelated_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:job_applicants", args=[self.job.slug]))
        self.assertEqual(response.status_code, 403)

    def test_seeker_cannot_access_applicant_detail_url(self):
        """403 — wrong role on the single-object employer URL (not just the
        list view) — covers IsApplicationJobOwnerMixin's own role check,
        distinct from JobApplicantsListView's manual dispatch() guard."""
        seeker = make_seeker("unrelated_seeker2")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:applicant_detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 403)

    def test_update_status_requires_ownership(self):
        """POST from a non-owning employer -> 403, no state change."""
        other_employer = make_employer("other_employer2")
        self.client.login(username=other_employer.username, password="Pass1234!")
        response = self.client.post(
            reverse("applications:update_status", args=[self.application.pk]),
            {"new_status": Application.Status.UNDER_REVIEW},
        )
        self.assertEqual(response.status_code, 403)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)


class InterviewSchedulingPermissionTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer)

    def test_shortlisted_application_allows_scheduling(self):
        """200 GET, form renders, for a SHORTLISTED application."""
        application = make_application(job=self.job, status=Application.Status.SHORTLISTED)
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:schedule_interview", args=[application.pk]))
        self.assertEqual(response.status_code, 200)

    def test_non_shortlisted_returns_403(self):
        """CanScheduleInterviewMixin denies non-SHORTLISTED applications."""
        for status in Application.Status.values:
            if status == Application.Status.SHORTLISTED:
                continue
            with self.subTest(status=status):
                application = make_application(
                    job=self.job, seeker=make_seeker(f"seeker_perm_{status}"), status=status
                )
                self.client.login(username=self.employer.username, password="Pass1234!")
                response = self.client.get(
                    reverse("applications:schedule_interview", args=[application.pk])
                )
                self.assertEqual(response.status_code, 403)

    def test_wrong_employer_returns_403(self):
        """Even for a SHORTLISTED application, the wrong employer gets 403."""
        application = make_application(job=self.job, status=Application.Status.SHORTLISTED)
        other_employer = make_employer("other_employer3")
        self.client.login(username=other_employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:schedule_interview", args=[application.pk]))
        self.assertEqual(response.status_code, 403)
