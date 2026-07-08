from django.db import models
from django.urls import reverse

from accounts.models import JobSeekerProfile, Resume
from applications.validators import validate_future_datetime
from jobs.models import Job


class Application(models.Model):
    """
    An application from a JobSeeker to a Job.
    FR-030 (apply), FR-031 (no duplicates), FR-032 (status tracking).
    Resume FK uses PROTECT to preserve the exact resume version submitted (docs/08 rationale).
    """

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under Review"
        SHORTLISTED = "shortlisted", "Shortlisted"
        REJECTED = "rejected", "Rejected"
        HIRED = "hired", "Hired"

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="applications")
    job_seeker = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name="applications")
    resume = models.ForeignKey(Resume, on_delete=models.PROTECT, related_name="applications")
    cover_letter = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("job", "job_seeker")]  # FR-031
        ordering = ["-applied_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["applied_at"]),
            models.Index(fields=["job", "status"]),  # employer applicant filtering
        ]

    def __str__(self):
        return f"{self.job_seeker.user.get_full_name()} → {self.job.title}"

    def get_absolute_url(self):
        return reverse("applications:detail", kwargs={"pk": self.pk})

    def get_employer_url(self):
        return reverse("applications:applicant_detail", kwargs={"pk": self.pk})

    @property
    def is_active(self):
        return self.status not in (self.Status.REJECTED, self.Status.HIRED)

    @property
    def can_schedule_interview(self):
        return self.status == self.Status.SHORTLISTED

    @property
    def latest_interview(self):
        return self.interviews.first()


class Interview(models.Model):
    """
    An interview scheduled against a shortlisted Application.
    FR-035 (interview scheduling).
    """

    class Mode(models.TextChoices):
        ONSITE = "onsite", "On-site"
        REMOTE = "remote", "Remote"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="interviews")
    scheduled_at = models.DateTimeField(validators=[validate_future_datetime])
    mode = models.CharField(max_length=10, choices=Mode.choices)
    location_or_link = models.CharField(
        max_length=500,
        help_text="Physical address for on-site interviews, or a meeting URL for remote ones.",
    )
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scheduled_at"]
        indexes = [models.Index(fields=["scheduled_at"]), models.Index(fields=["status"])]

    def __str__(self):
        return f"Interview for {self.application} @ {self.scheduled_at}"
