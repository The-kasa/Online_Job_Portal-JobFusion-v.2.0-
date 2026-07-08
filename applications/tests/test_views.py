from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from applications.exceptions import ApplicationError
from applications.models import Application
from applications.tests.factories import make_application, make_employer, make_job, make_seeker
from jobs.models import Job


class ApplyToJobViewTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer, status=Job.Status.PUBLISHED)
        self.seeker = make_seeker()

    def test_get_renders_confirm_page(self):
        """FR-030: GET shows job summary + resume preview."""
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:apply", args=[self.job.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.job.title)

    def test_post_creates_application_and_redirects(self):
        """POST creates Application and redirects to detail."""
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.post(
            reverse("applications:apply", args=[self.job.slug]), {"cover_letter": "Hello"}
        )
        application = Application.objects.get(job=self.job, job_seeker=self.seeker.job_seeker_profile)
        self.assertRedirects(response, reverse("applications:detail", args=[application.pk]))

    def test_post_without_active_resume_shows_error_message(self):
        """Service exception surfaces as messages.error()."""
        bare_seeker = make_seeker("bare_seeker", with_active_resume=False)
        self.client.login(username=bare_seeker.username, password="Pass1234!")
        response = self.client.post(
            reverse("applications:apply", args=[self.job.slug]), {"cover_letter": ""}, follow=True
        )
        self.assertFalse(Application.objects.filter(job=self.job).exists())
        messages = list(response.context["messages"])
        self.assertTrue(any("resume" in str(m).lower() for m in messages))

    def test_context_flags_already_applied(self):
        """context['existing_application'] set when applicable."""
        make_application(job=self.job, seeker=self.seeker)
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:apply", args=[self.job.slug]))
        self.assertIsNotNone(response.context["existing_application"])


class MyApplicationsListViewTests(TestCase):
    def setUp(self):
        self.seeker = make_seeker()

    def test_only_own_applications_shown(self):
        """Seeker sees only their own applications."""
        employer = make_employer()
        own = make_application(job=make_job(employer=employer, title="Job A"), seeker=self.seeker)
        other_seeker = make_seeker("other_seeker")
        make_application(job=make_job(employer=employer, title="Job B"), seeker=other_seeker)
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:mine"))
        self.assertEqual(list(response.context["applications"]), [own])

    def test_status_filter_narrows_results(self):
        """?status=shortlisted returns only shortlisted."""
        employer = make_employer()
        shortlisted = make_application(
            job=make_job(employer=employer, title="Job A"),
            seeker=self.seeker,
            status=Application.Status.SHORTLISTED,
        )
        make_application(
            job=make_job(employer=employer, title="Job B"),
            seeker=self.seeker,
            status=Application.Status.SUBMITTED,
        )
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:mine"), {"status": "shortlisted"})
        self.assertEqual(list(response.context["applications"]), [shortlisted])

    def test_invalid_status_filter_ignored(self):
        """?status=malicious_input returns all results (no error, no crash)."""
        make_application(seeker=self.seeker)
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:mine"), {"status": "malicious_input"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["applications"]), 1)

    def test_query_count_bounded(self):
        """Regression guard against N+1 on the list (10 applications across 10 jobs)."""
        employer = make_employer()
        for i in range(10):
            make_application(
                job=make_job(employer=employer, title=f"Job {i}"),
                seeker=self.seeker,
                status=Application.Status.SUBMITTED,
            )
        self.client.login(username=self.seeker.username, password="Pass1234!")
        # 10 = session load + auth user + job_seeker_profile lookup + pagination
        # count() + the annotated/select_related list query + interviews
        # prefetch + 3 for the test client's session-touch on this request +
        # 1 for notifications_context's count_unread() (M8a Phase 3b — runs
        # on every authenticated page render via the navbar).
        # The number that matters is that it stays constant as data grows
        # (10 applications here) rather than scaling with row count (N+1).
        with self.assertNumQueries(10):
            response = self.client.get(reverse("applications:mine"))
        self.assertEqual(response.status_code, 200)

    def test_pagination(self):
        """21+ applications produces 2 pages (paginate_by=20)."""
        employer = make_employer()
        for i in range(21):
            make_application(job=make_job(employer=employer, title=f"Job {i}"), seeker=self.seeker)
        self.client.login(username=self.seeker.username, password="Pass1234!")
        response = self.client.get(reverse("applications:mine"))
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)


class JobApplicantsListViewTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer)

    def test_employer_sees_applicants_for_own_job_only(self):
        own_applicant = make_application(job=self.job)
        other_job = make_job(employer=self.employer, title="Other Job")
        make_application(job=other_job, seeker=make_seeker("other_job_seeker"))
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:job_applicants", args=[self.job.slug]))
        self.assertEqual(list(response.context["applications"]), [own_applicant])

    def test_sort_whitelist_rejects_arbitrary_input(self):
        """?sort=name (not in whitelist) falls back to default, doesn't crash."""
        make_application(job=self.job)
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(
            reverse("applications:job_applicants", args=[self.job.slug]), {"sort": "name"}
        )
        self.assertEqual(response.status_code, 200)

    def test_status_filter_works(self):
        shortlisted = make_application(job=self.job, status=Application.Status.SHORTLISTED)
        make_application(
            job=self.job, seeker=make_seeker("seeker_other_status"), status=Application.Status.SUBMITTED
        )
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(
            reverse("applications:job_applicants", args=[self.job.slug]), {"status": "shortlisted"}
        )
        self.assertEqual(list(response.context["applications"]), [shortlisted])

    def test_query_count_bounded(self):
        for i in range(10):
            make_application(job=self.job, seeker=make_seeker(f"applicant_{i}"))
        self.client.login(username=self.employer.username, password="Pass1234!")
        # 10 = job lookup (ownership check) + session + auth user + pagination
        # count() + the list query + interviews prefetch + 3 for the test
        # client's session-touch + 1 for notifications_context's
        # count_unread() (M8a Phase 3b — runs on every authenticated page
        # render via the navbar). Constant regardless of applicant count
        # (10 here).
        with self.assertNumQueries(10):
            response = self.client.get(reverse("applications:job_applicants", args=[self.job.slug]))
        self.assertEqual(response.status_code, 200)


class ApplicantDetailViewTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer)
        self.seeker = make_seeker()
        self.application = make_application(job=self.job, seeker=self.seeker)

    def test_renders_full_profile(self):
        """Skills, education, experience, certificates all appear without error."""
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:applicant_detail", args=[self.application.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.seeker.username)

    def test_status_form_in_context(self):
        """context['status_form'] present with correctly restricted choices."""
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("applications:applicant_detail", args=[self.application.pk]))
        choices = [c[0] for c in response.context["status_form"].fields["new_status"].choices]
        self.assertIn(Application.Status.SHORTLISTED, choices)
        self.assertNotIn(Application.Status.HIRED, choices)


class UpdateApplicationStatusViewTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer)
        self.application = make_application(job=self.job)
        self.client.login(username=self.employer.username, password="Pass1234!")

    def test_post_valid_transition_succeeds(self):
        response = self.client.post(
            reverse("applications:update_status", args=[self.application.pk]),
            {"new_status": Application.Status.UNDER_REVIEW},
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.UNDER_REVIEW)
        self.assertRedirects(response, self.application.get_employer_url())

    def test_post_invalid_transition_shows_error(self):
        response = self.client.post(
            reverse("applications:update_status", args=[self.application.pk]),
            {"new_status": Application.Status.HIRED},
            follow=True,
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)
        messages = list(response.context["messages"])
        self.assertTrue(len(messages) > 0)

    def test_get_returns_405(self):
        """http_method_names=['post'] enforced."""
        response = self.client.get(reverse("applications:update_status", args=[self.application.pk]))
        self.assertEqual(response.status_code, 405)

    def test_service_layer_application_error_shows_error_message(self):
        """
        Rule 13 gap closure: form_valid()'s except ApplicationError branch.

        ApplicationStatusForm.clean_new_status() and change_application_status()
        both check the identical ALLOWED_TRANSITIONS dict, so this branch can't
        be reached through a normal request — the form already rejects any
        transition the service would also reject. Mocking the service call is
        the standard way to exercise this defense-in-depth branch directly.
        """
        with patch(
            "applications.views.change_application_status",
            side_effect=ApplicationError("boom"),
        ):
            response = self.client.post(
                reverse("applications:update_status", args=[self.application.pk]),
                {"new_status": Application.Status.UNDER_REVIEW},
                follow=True,
            )
        messages = list(response.context["messages"])
        self.assertTrue(any("boom" in str(m) for m in messages))
        self.assertRedirects(response, self.application.get_employer_url())


class ScheduleInterviewViewTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer)
        self.application = make_application(job=self.job, status=Application.Status.SHORTLISTED)
        self.client.login(username=self.employer.username, password="Pass1234!")

    def test_get_renders_form(self):
        response = self.client.get(reverse("applications:schedule_interview", args=[self.application.pk]))
        self.assertEqual(response.status_code, 200)

    def test_post_creates_interview_and_redirects(self):
        response = self.client.post(
            reverse("applications:schedule_interview", args=[self.application.pk]),
            {
                "scheduled_at": (timezone.now() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
                "mode": "remote",
                "location_or_link": "https://example.com",
                "notes": "",
            },
        )
        self.assertRedirects(response, self.application.get_employer_url())
        self.assertEqual(self.application.interviews.count(), 1)

    def test_past_datetime_form_error(self):
        response = self.client.post(
            reverse("applications:schedule_interview", args=[self.application.pk]),
            {
                "scheduled_at": (timezone.now() - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
                "mode": "remote",
                "location_or_link": "https://example.com",
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.application.interviews.count(), 0)

    def test_service_layer_application_error_shows_error_and_reinvalidates_form(self):
        """
        Rule 13 gap closure: form_valid()'s except ApplicationError branch.

        CanScheduleInterviewMixin.test_func() already blocks non-SHORTLISTED
        applications with a 403 before this view ever runs, so
        InterviewNotAllowedError can't be reached through a normal request —
        same defense-in-depth shape as UpdateApplicationStatusView above.
        """
        with patch(
            "applications.views.schedule_interview",
            side_effect=ApplicationError("boom"),
        ):
            response = self.client.post(
                reverse("applications:schedule_interview", args=[self.application.pk]),
                {
                    "scheduled_at": (timezone.now() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
                    "mode": "remote",
                    "location_or_link": "https://example.com",
                    "notes": "",
                },
                follow=True,
            )
        messages = list(response.context["messages"])
        self.assertTrue(any("boom" in str(m) for m in messages))
        self.assertEqual(self.application.interviews.count(), 0)


class JobDetailIntegrationTests(TestCase):
    """Tests for the Apply button state matrix on jobs/job_detail.html —
    exercises the JobDetailView.get_context_data() addition from Phase 4b."""

    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer, status=Job.Status.PUBLISHED)

    def test_button_shows_apply_when_seeker_has_resume(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", args=[self.job.slug]))
        self.assertContains(response, "Apply now")

    def test_button_shows_upload_resume_when_seeker_lacks_resume(self):
        seeker = make_seeker("bare_seeker", with_active_resume=False)
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", args=[self.job.slug]))
        self.assertContains(response, "Upload resume to apply")

    def test_button_shows_view_application_when_already_applied(self):
        seeker = make_seeker()
        make_application(job=self.job, seeker=seeker)
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", args=[self.job.slug]))
        self.assertContains(response, "View your application")

    def test_button_shows_closed_when_deadline_passed(self):
        Job.objects.filter(pk=self.job.pk).update(deadline=timezone.localdate() - timedelta(days=1))
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", args=[self.job.slug]))
        self.assertContains(response, "Applications closed")

    def test_button_shows_login_when_anonymous(self):
        response = self.client.get(reverse("jobs:detail", args=[self.job.slug]))
        self.assertContains(response, "Log in to apply")


class EmployerJobListApplicantCountTests(TestCase):
    """Phase 5 integration — annotate_applicant_counts is being used."""

    def setUp(self):
        self.employer = make_employer()

    def test_applicant_count_annotated_and_displayed(self):
        job = make_job(employer=self.employer)
        make_application(job=job, seeker=make_seeker("count_seeker_1"))
        make_application(job=job, seeker=make_seeker("count_seeker_2"))
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:my_jobs"))
        self.assertContains(response, "Applicants (2)")

    def test_zero_applicants_shown_as_zero(self):
        """Edge case: LEFT OUTER JOIN yields Count=0 for jobs with no applications."""
        make_job(employer=self.employer, title="Lonely Job")
        self.client.login(username=self.employer.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:my_jobs"))
        self.assertContains(response, "Applicants (0)")
