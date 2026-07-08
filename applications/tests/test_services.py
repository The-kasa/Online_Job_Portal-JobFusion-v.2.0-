from datetime import timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.exceptions import (
    DuplicateApplicationError,
    InterviewNotAllowedError,
    InvalidStatusTransitionError,
    JobNotOpenError,
    NoActiveResumeError,
)
from applications.models import Application, Interview
from applications.services import (
    ALLOWED_TRANSITIONS,
    change_application_status,
    schedule_interview,
    submit_application,
)
from applications.tests.factories import make_application, make_employer, make_job, make_seeker
from jobs.models import Job


class SubmitApplicationTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.job = make_job(employer=self.employer, status=Job.Status.PUBLISHED)
        self.seeker = make_seeker()

    def test_happy_path_creates_application(self):
        """FR-030: seeker applies successfully with active resume."""
        application = submit_application(
            job=self.job, job_seeker=self.seeker.job_seeker_profile, cover_letter="Hi there"
        )
        self.assertEqual(application.status, Application.Status.SUBMITTED)
        self.assertEqual(application.cover_letter, "Hi there")
        self.assertEqual(
            application.resume, self.seeker.job_seeker_profile.resumes.filter(is_active=True).first()
        )

    def test_duplicate_raises_error(self):
        """FR-031: applying twice raises DuplicateApplicationError."""
        submit_application(job=self.job, job_seeker=self.seeker.job_seeker_profile)
        with self.assertRaises(DuplicateApplicationError):
            submit_application(job=self.job, job_seeker=self.seeker.job_seeker_profile)

    def test_no_active_resume_raises_error(self):
        """Seeker without any resume can't apply."""
        bare_seeker = make_seeker("bare_seeker", with_active_resume=False)
        with self.assertRaises(NoActiveResumeError):
            submit_application(job=self.job, job_seeker=bare_seeker.job_seeker_profile)

    def test_seeker_with_inactive_resume_only_raises_error(self):
        """Edge case: seeker has resumes but none is is_active=True."""
        seeker = make_seeker("inactive_resume_seeker", with_active_resume=True)
        seeker.job_seeker_profile.resumes.update(is_active=False)
        with self.assertRaises(NoActiveResumeError):
            submit_application(job=self.job, job_seeker=seeker.job_seeker_profile)

    def test_unpublished_job_raises_error(self):
        """draft/pending_approval/archived jobs reject applications."""
        for status in [
            Job.Status.DRAFT,
            Job.Status.PENDING_APPROVAL,
            Job.Status.REJECTED,
            Job.Status.ARCHIVED,
        ]:
            with self.subTest(status=status):
                job = make_job(employer=self.employer, status=status, title=f"Job {status}")
                seeker = make_seeker(f"seeker_{status}")
                with self.assertRaises(JobNotOpenError):
                    submit_application(job=job, job_seeker=seeker.job_seeker_profile)

    def test_past_deadline_raises_error(self):
        """Deadline in the past rejects application even if status is published."""
        job = make_job(employer=self.employer, status=Job.Status.PUBLISHED, days_until_deadline=30)
        Job.objects.filter(pk=job.pk).update(deadline=timezone.localdate() - timedelta(days=1))
        job.refresh_from_db()
        with self.assertRaises(JobNotOpenError):
            submit_application(job=job, job_seeker=self.seeker.job_seeker_profile)

    def test_transaction_atomicity(self):
        """If Application.objects.create raises mid-flight, no partial rows exist."""
        with patch(
            "applications.services.Application.objects.create", side_effect=RuntimeError("boom")
        ):
            with self.assertRaises(RuntimeError):
                submit_application(job=self.job, job_seeker=self.seeker.job_seeker_profile)
        self.assertEqual(Application.objects.count(), 0)


class ChangeApplicationStatusTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.actor = self.employer

    def test_valid_transitions_succeed(self):
        """Every (from, to) pair in ALLOWED_TRANSITIONS is accepted."""
        for from_status, to_statuses in ALLOWED_TRANSITIONS.items():
            for to_status in to_statuses:
                with self.subTest(from_status=from_status, to_status=to_status):
                    application = make_application(
                        job=make_job(employer=self.employer, title=f"{from_status}-{to_status}"),
                        seeker=make_seeker(f"seeker_{from_status}_{to_status}"),
                        status=from_status,
                    )
                    updated = change_application_status(
                        application=application, new_status=to_status, actor=self.actor
                    )
                    self.assertEqual(updated.status, to_status)

    def test_invalid_transitions_raise_error(self):
        """Terminal states (rejected/hired) cannot transition further."""
        for from_status in (Application.Status.REJECTED, Application.Status.HIRED):
            with self.subTest(from_status=from_status):
                application = make_application(
                    job=make_job(employer=self.employer, title=f"terminal-{from_status}"),
                    seeker=make_seeker(f"seeker_terminal_{from_status}"),
                    status=from_status,
                )
                with self.assertRaises(InvalidStatusTransitionError):
                    change_application_status(
                        application=application,
                        new_status=Application.Status.SUBMITTED,
                        actor=self.actor,
                    )

    def test_updated_at_is_bumped(self):
        """updated_at auto_now is refreshed on status change."""
        application = make_application(
            job=make_job(employer=self.employer), status=Application.Status.SUBMITTED
        )
        original_updated_at = application.updated_at
        updated = change_application_status(
            application=application, new_status=Application.Status.UNDER_REVIEW, actor=self.actor
        )
        self.assertGreater(updated.updated_at, original_updated_at)


class ScheduleInterviewTests(TestCase):
    def setUp(self):
        self.employer = make_employer()
        self.actor = self.employer

    def test_happy_path_creates_interview(self):
        """FR-035: schedule on SHORTLISTED application succeeds."""
        application = make_application(
            job=make_job(employer=self.employer), status=Application.Status.SHORTLISTED
        )
        interview = schedule_interview(
            application=application,
            scheduled_at=timezone.now() + timedelta(days=3),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com",
            actor=self.actor,
        )
        self.assertEqual(interview.application, application)
        self.assertEqual(interview.status, Interview.Status.SCHEDULED)

    def test_non_shortlisted_raises_error(self):
        """Any non-SHORTLISTED status raises InterviewNotAllowedError."""
        for status in Application.Status.values:
            if status == Application.Status.SHORTLISTED:
                continue
            with self.subTest(status=status):
                application = make_application(
                    job=make_job(employer=self.employer, title=f"noninterview-{status}"),
                    seeker=make_seeker(f"seeker_ni_{status}"),
                    status=status,
                )
                with self.assertRaises(InterviewNotAllowedError):
                    schedule_interview(
                        application=application,
                        scheduled_at=timezone.now() + timedelta(days=1),
                        mode=Interview.Mode.REMOTE,
                        location_or_link="https://example.com",
                        actor=self.actor,
                    )

    def test_past_scheduled_at_raises_validation_error(self):
        """validate_future_datetime is enforced at the model level, so a
        service call with a past datetime fails full_clean when the form
        layer validates it — the service itself does not re-check this."""
        application = make_application(
            job=make_job(employer=self.employer), status=Application.Status.SHORTLISTED
        )
        interview = Interview(
            application=application,
            scheduled_at=timezone.now() - timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com",
        )
        with self.assertRaises(ValidationError):
            interview.full_clean()
