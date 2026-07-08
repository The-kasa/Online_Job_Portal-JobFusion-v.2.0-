from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

from accounts.validators import validate_image_size, validate_resume_file
from core.models import Skill


class User(AbstractUser):
    """Custom user model so AUTH_USER_MODEL can carry a role from day one.

    See docs/07_architecture.md, "Key Architectural Decisions" for why this
    replaces the default User instead of bolting a profile onto it later.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        EMPLOYER = "employer", "Employer"
        JOB_SEEKER = "job_seeker", "Job Seeker"

    role = models.CharField(max_length=20, choices=Role.choices)
    is_verified = models.BooleanField(default=False)
    phone = models.CharField(max_length=20, blank=True)

    # ─── Suspension (M7, per FR-055) ─────────────────────────────
    # is_suspended and is_active are deliberately separate:
    #   - is_active = Django's built-in login gate (may be False for any reason)
    #   - is_suspended = admin moderation action, with reason + audit trail
    # suspend_user (accounts/services.py) flips both to True/False atomically
    # so Django's default auth backend blocks login "for free" without a
    # custom AuthenticationBackend.
    # Reactivation must flip both back — verified by Phase 7 behavior tests,
    # not just flag-value assertions (Rule 10).
    is_suspended = models.BooleanField(
        default=False,
        help_text=(
            "True if the account has been suspended by an admin. "
            "Distinct from is_active — suspension is a moderation action "
            "with an audit trail; is_active is Django's built-in login gate."
        ),
    )
    suspension_reason = models.CharField(
        max_length=500,
        blank=True,
        help_text="Reason recorded by the admin who suspended the account.",
    )
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspended_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suspensions_issued",
        help_text="Admin who issued the suspension.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.get_full_name() or self.username


class JobSeekerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="job_seeker_profile"
    )
    photo = models.ImageField(
        upload_to="profiles/photos/", blank=True, null=True, validators=[validate_image_size]
    )
    bio = models.TextField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    date_of_birth = models.DateField(blank=True, null=True)
    skills = models.ManyToManyField(Skill, blank=True, related_name="job_seekers")
    profile_completion = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"Job Seeker: {self.user}"


class EmployerProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="employer_profile"
    )
    position = models.CharField(max_length=100, blank=True)
    is_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(blank=True, null=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="employer_approvals",
    )

    def __str__(self):
        return f"Employer: {self.user}"


class Education(models.Model):
    profile = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name="education")
    institution = models.CharField(max_length=255)
    degree = models.CharField(max_length=255)
    field_of_study = models.CharField(max_length=255, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(blank=True, null=True)
    currently_studying = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.degree} @ {self.institution}"


class Experience(models.Model):
    profile = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name="experience")
    company_name = models.CharField(max_length=255)
    job_title = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField(blank=True, null=True)
    currently_working = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.job_title} @ {self.company_name}"


class Certificate(models.Model):
    profile = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name="certificates")
    title = models.CharField(max_length=255)
    issuer = models.CharField(max_length=255)
    issue_date = models.DateField()
    credential_url = models.URLField(blank=True)
    file = models.FileField(upload_to="profiles/certificates/", blank=True, null=True)

    class Meta:
        ordering = ["-issue_date"]

    def __str__(self):
        return self.title


class Resume(models.Model):
    profile = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name="resumes")
    file = models.FileField(upload_to="resumes/", validators=[validate_resume_file])
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"Resume for {self.profile.user} ({self.uploaded_at:%Y-%m-%d})"
