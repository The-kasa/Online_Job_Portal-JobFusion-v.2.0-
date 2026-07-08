"""
M10 Phase 2 — Bulk actions.

reject_employer/reject_job both require a non-empty `reason` (verified
against accounts/services/moderation.py and jobs/services.py before
building BulkActionView) — the empty-reason tests below confirm the view
blocks the whole batch with one message rather than silently substituting
a placeholder reason with no audit value.
"""

from django.test import TestCase
from django.urls import reverse

from accounts.models import EmployerProfile
from applications.tests.factories import (
    make_admin,
    make_employer,
    make_job_category,
    make_pending_employer,
    make_pending_job,
    make_seeker,
)
from jobs.models import Job


class BulkActionPermissionTests(TestCase):
    def test_admin_can_post(self):
        admin = make_admin()
        pending = make_pending_employer("bulk_perm_emp")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "approve_employers", "selected_ids": [str(pending.employer_profile.pk)]},
        )
        self.assertEqual(response.status_code, 302)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_bulk_action"), {"action": "approve_employers", "selected_ids": ["1"]}
        )
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_bulk_action"), {"action": "approve_employers", "selected_ids": ["1"]}
        )
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected(self):
        response = self.client.post(
            reverse("dashboard:admin_bulk_action"), {"action": "approve_employers", "selected_ids": ["1"]}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class BulkApproveEmployersTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.login(username=self.admin.username, password="Pass1234!")

    def test_approves_multiple(self):
        emp1 = make_pending_employer("bulk_appr_emp1")
        emp2 = make_pending_employer("bulk_appr_emp2")

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {
                "action": "approve_employers",
                "selected_ids": [str(emp1.employer_profile.pk), str(emp2.employer_profile.pk)],
            },
            follow=True,
        )
        self.assertContains(response, "Successfully processed 2 item(s)")
        self.assertTrue(EmployerProfile.objects.get(pk=emp1.employer_profile.pk).is_approved)
        self.assertTrue(EmployerProfile.objects.get(pk=emp2.employer_profile.pk).is_approved)

    def test_partial_failure_reports_both_counts(self):
        """One valid id + one nonexistent id -> 1 success, 1 error, batch
        doesn't abort partway (Rule: partial success is surfaced, not hidden)."""
        emp1 = make_pending_employer("bulk_partial_emp1")

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "approve_employers", "selected_ids": [str(emp1.employer_profile.pk), "999999"]},
            follow=True,
        )
        self.assertContains(response, "Successfully processed 1 item(s)")
        self.assertContains(response, "1 item(s) could not be processed")
        self.assertTrue(EmployerProfile.objects.get(pk=emp1.employer_profile.pk).is_approved)

    def test_empty_selection_shows_warning(self):
        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "approve_employers", "selected_ids": []},
            follow=True,
        )
        self.assertContains(response, "No items selected")

    def test_invalid_action_rejected(self):
        emp = make_pending_employer("bulk_invalid_emp")
        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "delete_everything", "selected_ids": [str(emp.employer_profile.pk)]},
            follow=True,
        )
        self.assertContains(response, "Invalid action")
        self.assertFalse(EmployerProfile.objects.get(pk=emp.employer_profile.pk).is_approved)


class BulkRejectEmployersTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.login(username=self.admin.username, password="Pass1234!")

    def test_rejects_with_reason(self):
        emp = make_pending_employer("bulk_reject_emp")
        emp_pk = emp.employer_profile.pk

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "reject_employers", "selected_ids": [str(emp_pk)], "reason": "Incomplete info"},
            follow=True,
        )
        self.assertContains(response, "Successfully processed 1 item(s)")
        # reject_employer deletes the EmployerProfile row entirely
        # (verified against accounts/services/moderation.py) — confirm
        # that actually happened, not just that no error was raised.
        self.assertFalse(EmployerProfile.objects.filter(pk=emp_pk).exists())

    def test_blank_reason_blocks_whole_batch(self):
        emp = make_pending_employer("bulk_reject_blank_emp")
        emp_pk = emp.employer_profile.pk

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "reject_employers", "selected_ids": [str(emp_pk)], "reason": ""},
            follow=True,
        )
        self.assertContains(response, "A reason is required")
        self.assertTrue(EmployerProfile.objects.filter(pk=emp_pk).exists())

    def test_whitespace_only_reason_blocks_batch(self):
        emp = make_pending_employer("bulk_reject_ws_emp")
        emp_pk = emp.employer_profile.pk

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "reject_employers", "selected_ids": [str(emp_pk)], "reason": "   "},
            follow=True,
        )
        self.assertContains(response, "A reason is required")
        self.assertTrue(EmployerProfile.objects.filter(pk=emp_pk).exists())


class BulkJobActionsTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.login(username=self.admin.username, password="Pass1234!")
        self.employer = make_employer("bulk_job_emp")
        self.category = make_job_category()

    def test_bulk_approve_jobs(self):
        job1 = make_pending_job(employer=self.employer, category=self.category)
        job2 = make_pending_job(employer=self.employer, category=self.category)

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "approve_jobs", "selected_ids": [str(job1.pk), str(job2.pk)]},
            follow=True,
        )
        self.assertContains(response, "Successfully processed 2 item(s)")
        self.assertEqual(Job.objects.get(pk=job1.pk).status, Job.Status.PUBLISHED)
        self.assertEqual(Job.objects.get(pk=job2.pk).status, Job.Status.PUBLISHED)

    def test_bulk_reject_jobs_requires_reason(self):
        job = make_pending_job(employer=self.employer, category=self.category)

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "reject_jobs", "selected_ids": [str(job.pk)], "reason": ""},
            follow=True,
        )
        self.assertContains(response, "A reason is required")
        self.assertEqual(Job.objects.get(pk=job.pk).status, Job.Status.PENDING_APPROVAL)

    def test_bulk_reject_jobs_with_reason(self):
        job = make_pending_job(employer=self.employer, category=self.category)

        response = self.client.post(
            reverse("dashboard:admin_bulk_action"),
            {"action": "reject_jobs", "selected_ids": [str(job.pk)], "reason": "Duplicate posting"},
            follow=True,
        )
        self.assertContains(response, "Successfully processed 1 item(s)")
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.REJECTED)
        self.assertEqual(job.rejection_reason, "Duplicate posting")
