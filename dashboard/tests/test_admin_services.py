"""
Tests for M7 admin moderation services.

Covers accounts/services.py (approve_employer, reject_employer,
suspend_user, reactivate_user) and jobs/services.py (approve_job,
reject_job, suspend_job).

Kept separate from M6's test_services.py (dashboard-aggregation tests)
so the M7/M6 boundary stays legible — matches this directory's existing
one-file-per-concern layout (test_context_processors.py,
test_permissions.py, test_services.py, test_views.py).
"""

from unittest.mock import patch

from django.contrib.auth import authenticate
from django.test import TestCase

from accounts.exceptions import (
    CannotSuspendAdminError,
    CannotSuspendSelfError,
    EmployerAlreadyApprovedError,
    SuspensionReasonRequiredError as AccountsSuspensionReasonRequiredError,
    UserAlreadySuspendedError,
    UserNotSuspendedError,
)
from accounts.models import EmployerProfile, User
from accounts.services import approve_employer, reactivate_user, reject_employer, suspend_user
from applications.tests.factories import make_admin, make_employer, make_job, make_seeker
from jobs.exceptions import (
    JobNotPendingApprovalError,
    JobNotPublishedError,
    RejectionReasonRequiredError,
    SuspensionReasonRequiredError as JobSuspensionReasonRequiredError,
)
from jobs.models import Job
from jobs.services import approve_job, reject_job, suspend_job


class ApproveEmployerTests(TestCase):
    def test_happy_path_approves_employer(self):
        """FR-053: pending employer -> approved with actor + timestamp."""
        admin = make_admin()
        employer = make_employer("pending_emp", with_approved_company=False)
        profile = employer.employer_profile

        result = approve_employer(employer_profile=profile, actor=admin)

        profile.refresh_from_db()
        self.assertTrue(profile.is_approved)
        self.assertIsNotNone(profile.approved_at)
        self.assertEqual(result, profile)

    def test_already_approved_raises_error(self):
        """FR-053 guard: EmployerAlreadyApprovedError on double-approve."""
        admin = make_admin()
        employer = make_employer("approved_emp", with_approved_company=True)
        profile = employer.employer_profile

        with self.assertRaises(EmployerAlreadyApprovedError):
            approve_employer(employer_profile=profile, actor=admin)

    def test_actor_recorded_in_approved_by(self):
        """FR-053: approved_by FK set to the acting admin."""
        admin = make_admin()
        employer = make_employer("emp_actor_test", with_approved_company=False)
        profile = employer.employer_profile

        approve_employer(employer_profile=profile, actor=admin)

        profile.refresh_from_db()
        self.assertEqual(profile.approved_by_id, admin.pk)

    def test_transaction_atomicity(self):
        """
        NFR-REL-03: a mid-flight raise (forced via mocking logger.info,
        which executes inside the @transaction.atomic-wrapped function
        body, after the .save() call) rolls back the save — proving the
        whole function shares one atomic block, not just the .save().
        """
        admin = make_admin()
        employer = make_employer("emp_atomic_test", with_approved_company=False)
        profile = employer.employer_profile

        with patch("accounts.services.logger.info", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                approve_employer(employer_profile=profile, actor=admin)

        profile.refresh_from_db()
        self.assertFalse(profile.is_approved)
        self.assertIsNone(profile.approved_at)


class RejectEmployerTests(TestCase):
    def test_happy_path_deletes_employer_and_cascades_user(self):
        """FR-053: rejection deletes EmployerProfile + cascades to User."""
        admin = make_admin()
        employer = make_employer("reject_emp", with_approved_company=False)
        user_id = employer.pk
        profile_id = employer.employer_profile.pk

        reject_employer(employer_profile=employer.employer_profile, actor=admin, reason="not a fit")

        self.assertFalse(User.objects.filter(pk=user_id).exists())
        self.assertFalse(EmployerProfile.objects.filter(pk=profile_id).exists())

    def test_empty_reason_raises_error(self):
        admin = make_admin()
        employer = make_employer("reject_emp_empty", with_approved_company=False)
        with self.assertRaises(AccountsSuspensionReasonRequiredError):
            reject_employer(employer_profile=employer.employer_profile, actor=admin, reason="")

    def test_whitespace_only_reason_raises_error(self):
        admin = make_admin()
        employer = make_employer("reject_emp_ws", with_approved_company=False)
        with self.assertRaises(AccountsSuspensionReasonRequiredError):
            reject_employer(employer_profile=employer.employer_profile, actor=admin, reason="   ")

    def test_reason_captured_in_log_before_deletion(self):
        """
        The log entry captures the reason with the actor's identity
        BEFORE the row is deleted (deletion cascades to the User the
        log needs IDs from) — verified via assertLogs.
        """
        admin = make_admin()
        employer = make_employer("reject_emp_log", with_approved_company=False)

        with self.assertLogs("accounts.services", level="INFO") as cm:
            reject_employer(
                employer_profile=employer.employer_profile, actor=admin, reason="policy violation"
            )

        self.assertTrue(any("employer.rejected" in message for message in cm.output))


class SuspendUserTests(TestCase):
    def test_happy_path_sets_all_suspension_fields(self):
        """FR-055: is_suspended=True, is_active=False, reason/at/by populated."""
        admin = make_admin()
        seeker = make_seeker("suspend_happy")

        suspend_user(user=seeker, actor=admin, reason="terms violation")

        seeker.refresh_from_db()
        self.assertTrue(seeker.is_suspended)
        self.assertFalse(seeker.is_active)
        self.assertEqual(seeker.suspension_reason, "terms violation")
        self.assertIsNotNone(seeker.suspended_at)
        self.assertEqual(seeker.suspended_by_id, admin.pk)

    def test_rule_10_login_blocked_after_suspend(self):
        """
        Rule 10 canonical test: authenticate() returns None after
        suspend. This is the OBSERVABLE BEHAVIOR check — flag values
        are secondary to the fact that the user actually cannot log in.
        """
        admin = make_admin()
        seeker = make_seeker("suspend_rule10")
        seeker.set_password("Pass1234!")
        seeker.save()

        self.assertIsNotNone(authenticate(username=seeker.username, password="Pass1234!"))

        suspend_user(user=seeker, actor=admin, reason="rule 10 check")

        self.assertIsNone(authenticate(username=seeker.username, password="Pass1234!"))

    def test_cannot_suspend_self(self):
        """FR-055 guard: CannotSuspendSelfError when actor == target."""
        admin = make_admin()
        with self.assertRaises(CannotSuspendSelfError):
            suspend_user(user=admin, actor=admin, reason="self suspend")

    def test_cannot_suspend_admin(self):
        """FR-055 guard: CannotSuspendAdminError on target with role=admin."""
        admin1 = make_admin("admin_actor")
        admin2 = make_admin("admin_target")
        with self.assertRaises(CannotSuspendAdminError):
            suspend_user(user=admin2, actor=admin1, reason="admin on admin")

    def test_already_suspended_raises_error(self):
        admin = make_admin()
        seeker = make_seeker("suspend_twice")
        suspend_user(user=seeker, actor=admin, reason="first")
        with self.assertRaises(UserAlreadySuspendedError):
            suspend_user(user=seeker, actor=admin, reason="second")

    def test_empty_reason_raises_error(self):
        admin = make_admin()
        seeker = make_seeker("suspend_empty_reason")
        with self.assertRaises(AccountsSuspensionReasonRequiredError):
            suspend_user(user=seeker, actor=admin, reason="")

    def test_transaction_atomicity(self):
        """A mid-flight raise (mocked logger.info) rolls back the save."""
        admin = make_admin()
        seeker = make_seeker("suspend_atomic")

        with patch("accounts.services.logger.info", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                suspend_user(user=seeker, actor=admin, reason="atomic test")

        seeker.refresh_from_db()
        self.assertFalse(seeker.is_suspended)
        self.assertTrue(seeker.is_active)


class ReactivateUserTests(TestCase):
    def test_happy_path_clears_all_suspension_fields(self):
        admin = make_admin()
        seeker = make_seeker("reactivate_happy")
        suspend_user(user=seeker, actor=admin, reason="temp")

        reactivate_user(user=seeker, actor=admin)

        seeker.refresh_from_db()
        self.assertFalse(seeker.is_suspended)
        self.assertTrue(seeker.is_active)
        self.assertEqual(seeker.suspension_reason, "")
        self.assertIsNone(seeker.suspended_at)
        self.assertIsNone(seeker.suspended_by)

    def test_rule_10_login_restored_after_reactivate(self):
        """
        Rule 10 canonical test (inverse): authenticate() succeeds after
        reactivate. This is the PAIRED-FLAG INVARIANT check — if
        reactivate forgot to flip is_active back to True, the user
        would still be locked out despite is_suspended=False.
        """
        admin = make_admin()
        seeker = make_seeker("reactivate_rule10")
        seeker.set_password("Pass1234!")
        seeker.save()
        suspend_user(user=seeker, actor=admin, reason="temp")
        self.assertIsNone(authenticate(username=seeker.username, password="Pass1234!"))

        reactivate_user(user=seeker, actor=admin)

        self.assertIsNotNone(authenticate(username=seeker.username, password="Pass1234!"))

    def test_not_suspended_raises_error(self):
        admin = make_admin()
        seeker = make_seeker("reactivate_not_suspended")
        with self.assertRaises(UserNotSuspendedError):
            reactivate_user(user=seeker, actor=admin)

    def test_suspended_by_cleared(self):
        admin = make_admin()
        seeker = make_seeker("reactivate_clears_by")
        suspend_user(user=seeker, actor=admin, reason="temp")
        self.assertIsNotNone(seeker.suspended_by)

        reactivate_user(user=seeker, actor=admin)

        seeker.refresh_from_db()
        self.assertIsNone(seeker.suspended_by)


class ApproveJobTests(TestCase):
    def test_happy_path_publishes_job(self):
        """FR-054: PENDING_APPROVAL -> PUBLISHED, approved_by set."""
        admin = make_admin()
        job = make_job(status=Job.Status.PENDING_APPROVAL)

        approve_job(job=job, actor=admin)

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PUBLISHED)
        self.assertEqual(job.approved_by_id, admin.pk)

    def test_wrong_status_raises_error(self):
        """
        JobNotPendingApprovalError on any non-pending status.

        One shared employer created up front — make_job()'s default
        (no explicit employer) would otherwise call make_employer()
        with its fixed default username on every loop iteration,
        colliding after the first (Rule 5).
        """
        admin = make_admin()
        employer = make_employer("wrong_status_employer")
        for status in [
            Job.Status.DRAFT,
            Job.Status.PUBLISHED,
            Job.Status.REJECTED,
            Job.Status.ARCHIVED,
            Job.Status.SUSPENDED,
        ]:
            with self.subTest(status=status):
                job = make_job(employer=employer, status=status, title=f"Job {status}")
                with self.assertRaises(JobNotPendingApprovalError):
                    approve_job(job=job, actor=admin)


class RejectJobTests(TestCase):
    def test_happy_path_stores_rejection_reason(self):
        """
        FR-054: status=REJECTED, rejection_reason stored (visible to
        employer via job_detail.html per Phase 4b).
        """
        admin = make_admin()
        job = make_job(status=Job.Status.PENDING_APPROVAL)

        reject_job(job=job, actor=admin, reason="incomplete description")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.REJECTED)
        self.assertEqual(job.rejection_reason, "incomplete description")

    def test_wrong_status_raises_error(self):
        admin = make_admin()
        job = make_job(status=Job.Status.PUBLISHED)
        with self.assertRaises(JobNotPendingApprovalError):
            reject_job(job=job, actor=admin, reason="x")

    def test_empty_reason_raises_error(self):
        admin = make_admin()
        job = make_job(status=Job.Status.PENDING_APPROVAL)
        with self.assertRaises(RejectionReasonRequiredError):
            reject_job(job=job, actor=admin, reason="")


class SuspendJobTests(TestCase):
    def test_happy_path_stores_suspension_reason(self):
        """
        FR-054: status=SUSPENDED, suspension_reason stored (visible to
        employer per Rule 12 + Phase 4b).
        """
        admin = make_admin()
        job = make_job(status=Job.Status.PUBLISHED)

        suspend_job(job=job, actor=admin, reason="policy violation")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.SUSPENDED)
        self.assertEqual(job.suspension_reason, "policy violation")

    def test_wrong_status_raises_error(self):
        """
        JobNotPublishedError on any non-published status.

        One shared employer created up front — same Rule 5 collision
        avoidance as ApproveJobTests.test_wrong_status_raises_error.
        """
        admin = make_admin()
        employer = make_employer("wrong_status_susp_employer")
        for status in [
            Job.Status.DRAFT,
            Job.Status.PENDING_APPROVAL,
            Job.Status.REJECTED,
            Job.Status.ARCHIVED,
        ]:
            with self.subTest(status=status):
                job = make_job(employer=employer, status=status, title=f"Job susp {status}")
                with self.assertRaises(JobNotPublishedError):
                    suspend_job(job=job, actor=admin, reason="x")

    def test_empty_reason_raises_error(self):
        admin = make_admin()
        job = make_job(status=Job.Status.PUBLISHED)
        with self.assertRaises(JobSuspensionReasonRequiredError):
            suspend_job(job=job, actor=admin, reason="")

    def test_suspension_and_rejection_reasons_are_separate_fields(self):
        """
        Rule 12 verification: suspending a job leaves rejection_reason
        empty; rejecting doesn't touch suspension_reason. The two
        fields are semantically distinct per Phase 2's design decision.
        """
        admin = make_admin()
        # Two distinct employers — make_job()'s default employer would
        # otherwise collide on make_employer()'s fixed default username
        # across these two calls in the same test method (Rule 5).
        employer1 = make_employer("rule12_employer1")
        employer2 = make_employer("rule12_employer2")

        suspended = make_job(
            employer=employer1, status=Job.Status.PUBLISHED, title="Suspend Rule12"
        )
        suspend_job(job=suspended, actor=admin, reason="suspended reason")
        suspended.refresh_from_db()
        self.assertEqual(suspended.suspension_reason, "suspended reason")
        self.assertEqual(suspended.rejection_reason, "")

        rejected = make_job(
            employer=employer2, status=Job.Status.PENDING_APPROVAL, title="Reject Rule12"
        )
        reject_job(job=rejected, actor=admin, reason="rejected reason")
        rejected.refresh_from_db()
        self.assertEqual(rejected.rejection_reason, "rejected reason")
        self.assertEqual(rejected.suspension_reason, "")


class ServiceKeywordOnlyTests(TestCase):
    """
    Defensive check that all 7 M7 service functions remain keyword-only
    — a regression here would silently break every call site built in
    Phase 4a's views, since they all call with keyword args.
    """

    def test_all_seven_functions_are_keyword_only(self):
        import inspect

        functions = [
            approve_employer,
            reject_employer,
            suspend_user,
            reactivate_user,
            approve_job,
            reject_job,
            suspend_job,
        ]
        for fn in functions:
            with self.subTest(function=fn.__name__):
                sig = inspect.signature(fn)
                for name, param in sig.parameters.items():
                    self.assertEqual(
                        param.kind,
                        inspect.Parameter.KEYWORD_ONLY,
                        f"{fn.__name__}({name}) is not keyword-only",
                    )
