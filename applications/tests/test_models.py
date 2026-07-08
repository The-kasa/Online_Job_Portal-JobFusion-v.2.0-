from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application, Interview
from applications.tests.factories import make_application, make_job, make_seeker


class ApplicationModelTests(TestCase):
    def test_str_representation(self):
        """Application.__str__ returns 'Seeker Name → Job Title'."""
        seeker = make_seeker()
        seeker.first_name = "Ada"
        seeker.last_name = "Lovelace"
        seeker.save()
        job = make_job()
        application = make_application(job=job, seeker=seeker)
        self.assertEqual(str(application), f"Ada Lovelace → {job.title}")

    def test_get_absolute_url_reverses_to_seeker_detail(self):
        """FR-032: seeker's detail URL for their own application."""
        application = make_application()
        self.assertEqual(application.get_absolute_url(), f"/applications/{application.pk}/")

    def test_get_employer_url_reverses_to_manage_detail(self):
        """FR-033: employer's detail URL for viewing this applicant."""
        application = make_application()
        self.assertEqual(application.get_employer_url(), f"/applications/manage/{application.pk}/")

    def test_default_status_is_submitted(self):
        """FR-032: freshly-created applications start in SUBMITTED."""
        application = make_application()
        self.assertEqual(application.status, Application.Status.SUBMITTED)

    def test_unique_together_prevents_duplicate_at_db_level(self):
        """FR-031: DB-level unique constraint on (job, job_seeker) — the
        belt-and-braces test; the service-level check is in test_services.py."""
        job = make_job()
        seeker = make_seeker()
        make_application(job=job, seeker=seeker)
        with self.assertRaises(IntegrityError):
            Application.objects.create(
                job=job,
                job_seeker=seeker.job_seeker_profile,
                resume=seeker.job_seeker_profile.resumes.first(),
            )

    def test_ordering_by_applied_at_desc(self):
        """Meta.ordering places newest applications first."""
        job = make_job()
        older = make_application(job=job, seeker=make_seeker("seeker_older"))
        newer = make_application(job=job, seeker=make_seeker("seeker_newer"))
        self.assertEqual(list(Application.objects.all()), [newer, older])

    def test_is_active_property(self):
        """is_active True for non-terminal statuses, False for hired/rejected."""
        job = make_job()
        for status, expected in [
            (Application.Status.SUBMITTED, True),
            (Application.Status.UNDER_REVIEW, True),
            (Application.Status.SHORTLISTED, True),
            (Application.Status.REJECTED, False),
            (Application.Status.HIRED, False),
        ]:
            with self.subTest(status=status):
                application = make_application(
                    job=job, seeker=make_seeker(f"seeker_{status}"), status=status
                )
                self.assertEqual(application.is_active, expected)

    def test_can_schedule_interview_only_for_shortlisted(self):
        """FR-035 precondition."""
        job = make_job()
        for status in Application.Status.values:
            with self.subTest(status=status):
                application = make_application(
                    job=job, seeker=make_seeker(f"seeker_cs_{status}"), status=status
                )
                expected = status == Application.Status.SHORTLISTED
                self.assertEqual(application.can_schedule_interview, expected)

    def test_latest_interview_returns_most_recent_or_none(self):
        """latest_interview property returns the latest scheduled Interview."""
        application = make_application(status=Application.Status.SHORTLISTED)
        self.assertIsNone(application.latest_interview)

        earlier = Interview.objects.create(
            application=application,
            scheduled_at=timezone.now() + timedelta(days=5),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/a",
        )
        later = Interview.objects.create(
            application=application,
            scheduled_at=timezone.now() + timedelta(days=10),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/b",
        )
        # Meta.ordering=['-scheduled_at'] means the furthest-future one sorts first.
        self.assertEqual(application.latest_interview, later)
        self.assertNotEqual(application.latest_interview, earlier)


class InterviewModelTests(TestCase):
    def test_str_representation(self):
        """Interview.__str__ names the application and scheduled time."""
        application = make_application(status=Application.Status.SHORTLISTED)
        scheduled_at = timezone.now() + timedelta(days=3)
        interview = Interview.objects.create(
            application=application,
            scheduled_at=scheduled_at,
            mode=Interview.Mode.ONSITE,
            location_or_link="123 Main St",
        )
        self.assertEqual(str(interview), f"Interview for {application} @ {scheduled_at}")

    def test_scheduled_at_must_be_future(self):
        """validate_future_datetime enforced on full_clean()."""
        application = make_application(status=Application.Status.SHORTLISTED)
        interview = Interview(
            application=application,
            scheduled_at=timezone.now() - timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com",
        )
        with self.assertRaises(ValidationError):
            interview.full_clean()

    def test_default_status_is_scheduled(self):
        """Freshly-created interviews start in SCHEDULED."""
        application = make_application(status=Application.Status.SHORTLISTED)
        interview = Interview.objects.create(
            application=application,
            scheduled_at=timezone.now() + timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com",
        )
        self.assertEqual(interview.status, Interview.Status.SCHEDULED)

    def test_ordering_by_scheduled_at_desc(self):
        """Meta.ordering places the furthest-future interview first."""
        application = make_application(status=Application.Status.SHORTLISTED)
        soon = Interview.objects.create(
            application=application,
            scheduled_at=timezone.now() + timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/a",
        )
        later = Interview.objects.create(
            application=application,
            scheduled_at=timezone.now() + timedelta(days=20),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/b",
        )
        self.assertEqual(list(Interview.objects.all()), [later, soon])
