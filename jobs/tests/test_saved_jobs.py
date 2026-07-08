"""
Tests for the SavedJob feature (M8b-i): model, services, views.

Covers:
- SavedJob model: uniqueness, ordering, cascade behavior, __str__
- jobs.services: save_job/unsave_job idempotency, get_saved_jobs
  scoping, count_saved_jobs
- Views: Rule 9 5-state matrix (role-gated via JobSeekerRequiredMixin),
  Rule 14 explicit template resolution, Rule 16 empty/populated states
- Rule 12: SavedJob is distinct from Application
- Dashboard integration: saved_jobs_count reflects real state
"""

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from applications.tests.factories import make_admin, make_employer, make_job, make_seeker
from jobs.models import Job, SavedJob
from jobs.services import count_saved_jobs, get_saved_jobs, save_job, unsave_job


def make_plain_superuser(username="plain_superuser_savedjob"):
    """create_superuser does not set role — used for the Rule 9 canonical
    'is_superuser is not sufficient' check."""
    return User.objects.create_superuser(
        username=username, email=f"{username}@example.com", password="Pass1234!"
    )


class SavedJobModelTests(TestCase):
    def setUp(self):
        self.profile = make_seeker("savedjob_model_seeker").job_seeker_profile
        self.employer = make_employer("savedjob_model_employer")
        self.job = make_job(employer=self.employer, status=Job.Status.PUBLISHED)

    def test_str_includes_username_and_job_title(self):
        """__str__ format for admin/debug readability."""
        saved = SavedJob.objects.create(job=self.job, job_seeker=self.profile)
        s = str(saved)
        self.assertIn(self.profile.user.username, s)
        self.assertIn(self.job.title, s)

    def test_unique_constraint_prevents_duplicate_save(self):
        """docs/08 + FR-077: unique_together(job, job_seeker) prevents the
        same seeker from saving the same job twice, verified via
        IntegrityError at the DB layer."""
        SavedJob.objects.create(job=self.job, job_seeker=self.profile)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                SavedJob.objects.create(job=self.job, job_seeker=self.profile)

    def test_ordering_by_saved_at_descending(self):
        """Meta.ordering: newest saves first, matching Application's
        -applied_at pattern."""
        job2 = make_job(
            employer=self.employer, status=Job.Status.PUBLISHED, title="Second Save Job"
        )
        first = SavedJob.objects.create(job=self.job, job_seeker=self.profile)
        second = SavedJob.objects.create(job=job2, job_seeker=self.profile)
        saved = list(SavedJob.objects.filter(job_seeker=self.profile))
        self.assertEqual(saved[0].pk, second.pk)
        self.assertEqual(saved[1].pk, first.pk)

    def test_cascade_on_user_delete(self):
        """docs/08: on_delete=CASCADE — deleting the seeker's User removes
        their saved jobs."""
        SavedJob.objects.create(job=self.job, job_seeker=self.profile)
        self.profile.user.delete()
        self.assertEqual(SavedJob.objects.count(), 0)

    def test_cascade_on_job_delete(self):
        """docs/08: deleting the Job removes all saves of it."""
        SavedJob.objects.create(job=self.job, job_seeker=self.profile)
        self.job.delete()
        self.assertEqual(SavedJob.objects.count(), 0)


class SavedJobServiceTests(TestCase):
    def setUp(self):
        self.profile = make_seeker("savedjob_svc_seeker").job_seeker_profile
        self.job = make_job(status=Job.Status.PUBLISHED)

    def test_save_job_creates_row(self):
        """FR-077: save_job creates a SavedJob row on first call."""
        saved, created = save_job(job_seeker=self.profile, job=self.job)
        self.assertTrue(created)
        self.assertIsNotNone(saved.pk)

    def test_save_job_is_idempotent(self):
        """FR-077: calling save_job twice does not raise; second call
        returns (existing_row, created=False)."""
        saved1, created1 = save_job(job_seeker=self.profile, job=self.job)
        saved2, created2 = save_job(job_seeker=self.profile, job=self.job)
        self.assertTrue(created1)
        self.assertFalse(created2)
        self.assertEqual(saved1.pk, saved2.pk)

    def test_unsave_job_deletes_row(self):
        """FR-077 (inverse): unsave_job returns True when a row was
        deleted."""
        save_job(job_seeker=self.profile, job=self.job)
        deleted = unsave_job(job_seeker=self.profile, job=self.job)
        self.assertTrue(deleted)

    def test_unsave_job_is_idempotent(self):
        """FR-077 (inverse): unsave_job returns False when nothing to
        delete, no exception."""
        deleted = unsave_job(job_seeker=self.profile, job=self.job)
        self.assertFalse(deleted)

    def test_get_saved_jobs_scoped_to_seeker(self):
        """FR-078: get_saved_jobs returns only the requesting seeker's
        saves, never another user's."""
        other_profile = make_seeker("savedjob_svc_other").job_seeker_profile
        save_job(job_seeker=self.profile, job=self.job)
        save_job(job_seeker=other_profile, job=self.job)

        result = get_saved_jobs(job_seeker=self.profile)
        self.assertEqual(result.count(), 1)
        self.assertEqual(result.first().job_seeker, self.profile)

    def test_count_saved_jobs_returns_correct_count(self):
        """Companion to the other service tests — count matches state
        across the save/unsave lifecycle."""
        self.assertEqual(count_saved_jobs(job_seeker=self.profile), 0)
        save_job(job_seeker=self.profile, job=self.job)
        self.assertEqual(count_saved_jobs(job_seeker=self.profile), 1)
        unsave_job(job_seeker=self.profile, job=self.job)
        self.assertEqual(count_saved_jobs(job_seeker=self.profile), 0)


class SavedJobsListViewTests(TestCase):
    """Rule 9 5-state matrix (role-gated via JobSeekerRequiredMixin) +
    Rule 14 + Rule 16 + Rule 6."""

    def setUp(self):
        self.url = reverse("jobs:saved_list")

    def test_anonymous_redirects_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_employer_gets_403(self):
        employer = make_employer("savedlist_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_403(self):
        admin = make_admin("savedlist_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_seeker_gets_200(self):
        seeker = make_seeker("savedlist_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_role_gets_403(self):
        """Rule 9 canonical: is_superuser without role='job_seeker' does
        NOT bypass JobSeekerRequiredMixin."""
        superuser = make_plain_superuser("savedlist_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_empty_state(self):
        """Rule 16: empty state message when no saved jobs."""
        seeker = make_seeker("savedlist_empty_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertContains(response, "haven't saved any jobs")

    def test_populated_state(self):
        """Rule 16: saved jobs render correctly."""
        seeker = make_seeker("savedlist_populated_seeker")
        job = make_job(status=Job.Status.PUBLISHED, title="Populated List Job")
        save_job(job_seeker=seeker.job_seeker_profile, job=job)

        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertContains(response, job.title)

    def test_rule_14_explicit_template_resolves(self):
        """Rule 14 corollary (M8a Phase 4b): explicit template resolves,
        no jobs/savedjob_list.html fallback."""
        seeker = make_seeker("savedlist_rule14_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self.url)
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "jobs/saved_jobs.html")
        self.assertNotIn("jobs/savedjob_list.html", template_names)

    def test_query_count_bounded(self):
        """
        Rule 6: SavedJobsListView query count is bounded and stable
        under scale (10 saved jobs seeded). Bound: 9, observed:
          1. session lookup
          2. auth user lookup
          3. job_seeker_profile fetch (reverse OneToOne accessor)
          4. pagination COUNT(*) on SavedJob queryset
          5. notifications_context count_unread
          6. paginated slice SELECT with select_related (job, company, category)
          7-9. session save (SAVEPOINT/UPDATE/RELEASE - client.login() bookkeeping)
        Constant regardless of row count (not O(n)).
        """
        seeker = make_seeker("savedlist_qc_seeker")
        employer = make_employer("savedlist_qc_employer")
        for i in range(10):
            job = make_job(employer=employer, status=Job.Status.PUBLISHED, title=f"QC Save Job {i}")
            save_job(job_seeker=seeker.job_seeker_profile, job=job)

        self.client.login(username=seeker.username, password="Pass1234!")
        with self.assertNumQueries(9):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)


class SaveJobViewTests(TestCase):
    """POST-only, role-gated (JobSeekerRequiredMixin), idempotent."""

    def setUp(self):
        self.job = make_job(status=Job.Status.PUBLISHED, title="Save View Job")
        self.url = reverse("jobs:save", kwargs={"slug": self.job.slug})

    def test_anonymous_redirects_to_login(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_employer_gets_403(self):
        employer = make_employer("saveview_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_403(self):
        admin = make_admin("saveview_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 403)

    def test_seeker_post_creates_savedjob(self):
        seeker = make_seeker("saveview_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            SavedJob.objects.filter(job=self.job, job_seeker=seeker.job_seeker_profile).exists()
        )

    def test_seeker_post_twice_shows_already_saved_message(self):
        """Idempotent branch: second POST hits created=False and the
        'already in your saved jobs' info message, not an error."""
        seeker = make_seeker("saveview_twice_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        self.client.post(self.url)
        response = self.client.post(self.url, follow=True)
        messages = [str(m) for m in response.context["messages"]]
        self.assertTrue(any("already in your saved jobs" in m for m in messages))

    def test_get_returns_405(self):
        """Rule 5/M5 discipline: state mutation, POST-only."""
        seeker = make_seeker("saveview_get_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)


class UnsaveJobViewTests(TestCase):
    """Symmetric to SaveJobViewTests."""

    def setUp(self):
        self.job = make_job(status=Job.Status.PUBLISHED, title="Unsave View Job")
        self.url = reverse("jobs:unsave", kwargs={"slug": self.job.slug})

    def test_anonymous_redirects_to_login(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)

    def test_employer_gets_403(self):
        employer = make_employer("unsaveview_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_403(self):
        admin = make_admin("unsaveview_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 403)

    def test_seeker_post_deletes_savedjob(self):
        seeker = make_seeker("unsaveview_seeker")
        save_job(job_seeker=seeker.job_seeker_profile, job=self.job)
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            SavedJob.objects.filter(job=self.job, job_seeker=seeker.job_seeker_profile).exists()
        )

    def test_seeker_post_when_not_saved_shows_not_saved_message(self):
        """Idempotent branch: POST on a never-saved job hits
        deleted=False and the 'was not in your saved jobs' info
        message, not an error."""
        seeker = make_seeker("unsaveview_notsaved_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(self.url, follow=True)
        messages = [str(m) for m in response.context["messages"]]
        self.assertTrue(any("was not in your saved jobs" in m for m in messages))

    def test_get_returns_405(self):
        seeker = make_seeker("unsaveview_get_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)


class SavedJobVsApplicationDistinctnessTests(TestCase):
    """Rule 12: SavedJob and Application are semantically distinct. A save
    doesn't imply an apply, and vice versa."""

    def test_save_without_apply_creates_no_application(self):
        seeker = make_seeker("distinct_save_seeker")
        job = make_job(status=Job.Status.PUBLISHED)
        save_job(job_seeker=seeker.job_seeker_profile, job=job)

        from applications.models import Application

        self.assertFalse(
            Application.objects.filter(job=job, job_seeker=seeker.job_seeker_profile).exists()
        )

    def test_apply_without_save_creates_no_savedjob(self):
        """Applying to a job does NOT auto-save it — SavedJob remains a
        distinct, user-driven action."""
        from applications.tests.factories import make_application

        seeker = make_seeker("distinct_apply_seeker")
        job = make_job(status=Job.Status.PUBLISHED)
        make_application(job=job, seeker=seeker)

        self.assertEqual(
            SavedJob.objects.filter(job=job, job_seeker=seeker.job_seeker_profile).count(),
            0,
        )


class SavedJobDashboardIntegrationTests(TestCase):
    """Verifies the M6/M7 stub wire-in works end-to-end: Phase 4b's
    service swap -> dashboard tile shows the real count."""

    def test_dashboard_reflects_saved_jobs_count(self):
        seeker = make_seeker("dash_savedjob_seeker")
        job = make_job(status=Job.Status.PUBLISHED)
        save_job(job_seeker=seeker.job_seeker_profile, job=job)

        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:home"))
        if response.status_code == 302:
            response = self.client.get(response.url)

        self.assertEqual(response.context["stats"]["saved_jobs_count"], 1)
        self.assertContains(response, reverse("jobs:saved_list"))
