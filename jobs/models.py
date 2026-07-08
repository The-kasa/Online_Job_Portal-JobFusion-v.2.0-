from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import JobSeekerProfile
from core.models import Skill
from jobs.validators import validate_future_date


class JobCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = "job categories"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Job(models.Model):
    class JobType(models.TextChoices):
        INTERNSHIP = "internship", "Internship"
        FULL_TIME = "full_time", "Full-Time"
        PART_TIME = "part_time", "Part-Time"
        CONTRACT = "contract", "Contract"
        REMOTE = "remote", "Remote"
        HYBRID = "hybrid", "Hybrid"
        ON_SITE = "on_site", "On-site"

    class ExperienceLevel(models.TextChoices):
        ENTRY = "entry", "Entry"
        MID = "mid", "Mid"
        SENIOR = "senior", "Senior"
        LEAD = "lead", "Lead"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING_APPROVAL = "pending_approval", "Pending Approval"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"
        SUSPENDED = "suspended", "Suspended"  # M7, FR-054: admin-suspended (distinct from employer-archived)

    company = models.ForeignKey("companies.Company", on_delete=models.CASCADE, related_name="jobs")
    category = models.ForeignKey(JobCategory, on_delete=models.PROTECT, related_name="jobs")
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = models.TextField()
    job_type = models.CharField(max_length=20, choices=JobType.choices)
    salary_min = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    salary_max = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    experience_level = models.CharField(max_length=20, choices=ExperienceLevel.choices)
    location = models.CharField(max_length=255)
    is_remote = models.BooleanField(default=False)
    required_skills = models.ManyToManyField(Skill, blank=True, related_name="jobs")
    benefits = models.TextField(blank=True)
    deadline = models.DateField(validators=[validate_future_date])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    is_featured = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="approved_jobs",
    )
    # ─── Rejection (M7, per FR-054) ──────────────────────────────
    # User-facing: shown to the employer on their job management page
    # when status == REJECTED. Cannot wait for M8's AuditLog because it's
    # the employer's only channel to understand why their job was rejected.
    rejection_reason = models.CharField(
        max_length=500,
        blank=True,
        help_text=(
            "Reason recorded by the admin when rejecting this job. "
            "Shown to the employer on their job management page."
        ),
    )
    # Separate from rejection_reason — a suspended job was previously
    # published, not merely never-approved, so it carries a distinct
    # user-facing message. Mirrors accounts.User.suspension_reason naming.
    suspension_reason = models.CharField(
        max_length=500,
        blank=True,
        help_text=(
            "Reason recorded by the admin when suspending this (previously "
            "published) job. Shown to the employer on their job management page."
        ),
    )
    views_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["job_type"]),
            models.Index(fields=["location"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Job.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                counter += 1
                slug = f"{base_slug}-{counter}"
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return self.deadline < timezone.localdate()

    def __str__(self):
        return self.title


# ═══════════════════════════════════════════════════════════════
# M8b-i — SavedJob (FR-077, FR-078)
# ═══════════════════════════════════════════════════════════════


class SavedJob(models.Model):
    """
    A job saved by a job seeker for later review.

    FR-077: job seeker can save a job for later.
    FR-078: job seeker can view a list of their saved jobs.

    Structural mirror of applications.Application:
      - FK to JobSeekerProfile (not User), matching M5's pattern
      - unique_together (job, job_seeker) preventing double-save
      - related_name conventions matching Application

    Distinct from Application (Rule 12): a saved job may or may not
    become an application. A user might save jobs to compare later
    without applying to any, or apply without saving.
    """

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="saved_by")
    job_seeker = models.ForeignKey(
        JobSeekerProfile, on_delete=models.CASCADE, related_name="saved_jobs"
    )
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # docs/08 spec: unique_together on (job, job_seeker)
        unique_together = [("job", "job_seeker")]
        # Frequently-filtered: a seeker's saved jobs, ordered by recency
        indexes = [
            models.Index(fields=["job_seeker", "saved_at"]),
        ]
        # Newest saves first — matches Application's -applied_at pattern
        ordering = ["-saved_at"]

    def __str__(self):
        return f"{self.job_seeker.user.username} saved {self.job.title}"
