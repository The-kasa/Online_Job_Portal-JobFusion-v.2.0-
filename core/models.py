from django.conf import settings
from django.utils.text import slugify

from django.db import models


class Skill(models.Model):
    """Shared skill tag, M2M'd from both accounts.JobSeekerProfile and jobs.Job.

    Lives in core (not accounts or jobs) to avoid a circular app dependency —
    see docs/07_architecture.md, "Why this app split".
    """

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True, blank=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# ═══════════════════════════════════════════════════════════════
# M8a — Activity and audit logs (FR-073, FR-074, FR-075, FR-076)
# ═══════════════════════════════════════════════════════════════


class ActivityLog(models.Model):
    """
    Record of user actions taken on the platform.

    FR-073: system logs key user actions (login, job posted, application
    submitted).
    FR-074: admin can view a user's activity log.

    DISTINCT from AuditLog (per Rule 12):
    - ActivityLog = "this user did something" (owned by the user)
    - AuditLog = "this admin moderated something" (owned by the actor)
    """

    ACTION_CHOICES = [
        ("user.login", "Logged In"),
        ("user.register", "Registered"),
        ("profile.updated", "Profile Updated"),
        ("resume.uploaded", "Resume Uploaded"),
        ("job.posted", "Job Posted"),
        ("job.updated", "Job Updated"),
        ("job.archived", "Job Archived"),
        ("application.submitted", "Application Submitted"),
        ("interview.attended", "Interview Attended"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="activity_log",
    )
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    description = models.CharField(max_length=500, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["action"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        when = self.created_at.strftime("%Y-%m-%d %H:%M")
        return f"{self.user.username}: {self.get_action_display()} @ {when}"


class AuditLog(models.Model):
    """
    Record of admin moderation actions with before/after state.

    FR-075: system records before/after state for sensitive admin actions
    (approvals, suspensions, deletions).
    FR-076: admin can view the audit trail with filtering by
    actor/date/action_type.

    Design decisions (Phase 0/1 audit):
    - actor: SET_NULL on delete (audit records outlive actors per
      docs/08_database_design.md's Relationship Rationale — the one FK
      in the schema deliberately allowed to become orphaned).
    - Target reference: plain model_name + object_id (docs/08's spec),
      NOT GenericForeignKey — this codebase has no existing generic-relation
      precedent, and docs/08 doesn't call for one. Trade-off: no direct ORM
      fetch of the target; before_state/after_state carry enough context
      for FR-076's filtered viewer.
    - action_type choices: docs/08 specifies generic categories
      (create/update/delete/approve/reject/suspend), not per-model-action
      strings. One additive category not in docs/08's literal list:
      'reactivate' — none of the six generic categories describe
      reactivate_user (FR-055) accurately; 'update' would lose the
      specific, filterable meaning FR-076 needs.
    - No metadata or target_repr fields — before_state/after_state JSON
      carries any additional context (e.g. a rejection reason lives in
      after_state).
    """

    ACTION_TYPE_CHOICES = [
        ("create", "Create"),
        ("update", "Update"),
        ("delete", "Delete"),
        ("approve", "Approve"),
        ("reject", "Reject"),
        ("suspend", "Suspend"),
        ("reactivate", "Reactivate"),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="audit_actions",
        help_text=(
            "Admin who performed the action. NULL if the admin's account "
            "was later deleted (audit records outlive actors)."
        ),
    )
    action_type = models.CharField(max_length=50, choices=ACTION_TYPE_CHOICES)
    model_name = models.CharField(
        max_length=100,
        help_text="Class name of the target (e.g., 'User', 'Job').",
    )
    object_id = models.PositiveBigIntegerField()
    before_state = models.JSONField(default=dict, blank=True)
    after_state = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["action_type"]),
            models.Index(fields=["created_at"]),
            models.Index(fields=["model_name", "object_id"]),
        ]

    def __str__(self):
        actor_repr = self.actor.username if self.actor else "[deleted admin]"
        target = f"{self.model_name}#{self.object_id}"
        return f"{actor_repr}: {self.get_action_type_display()} on {target}"


# ═══════════════════════════════════════════════════════════════
# M10 Phase 2 — Site settings singleton
# ═══════════════════════════════════════════════════════════════


class SiteSettings(models.Model):
    """
    Singleton model for site-wide settings, editable by admins via
    dashboard:admin_site_settings.

    pk is pinned to 1 in save() and delete() is a no-op — there is
    exactly one row, ever. .load() is the only supported way to fetch
    it (get_or_create avoids a fixture/data-migration dependency for
    the first-ever admin visit to the settings page).
    """

    site_name = models.CharField(max_length=100, default="JobFusion")
    tagline = models.CharField(max_length=200, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    facebook_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)

    # Feature toggles
    allow_public_registration = models.BooleanField(default=True)
    show_salary_ranges = models.BooleanField(default=True)
    show_company_size = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Site Settings"


# ═══════════════════════════════════════════════════════════════
# M10 — Contact Us page (public inquiry form)
# ═══════════════════════════════════════════════════════════════


class ContactMessage(models.Model):
    """
    Public contact form submission.

    Deliberately smaller than a full support-inbox model: there's no
    admin inbox UI in this project, so read-tracking fields (read_at,
    read_by, admin_notes) would have nothing to set them — triage
    happens via Django admin instead, where `status` is a list_filter/
    list_editable field.
    """

    class Status(models.TextChoices):
        NEW = "new", "New"
        READ = "read", "Read"
        REPLIED = "replied", "Replied"
        ARCHIVED = "archived", "Archived"
        SPAM = "spam", "Spam"

    class UserType(models.TextChoices):
        JOB_SEEKER = "job_seeker", "Job Seeker"
        EMPLOYER = "employer", "Employer"
        VISITOR = "visitor", "Visitor / Just Browsing"
        OTHER = "other", "Other"

    class InquiryType(models.TextChoices):
        GENERAL = "general", "General Inquiry"
        SUPPORT = "support", "Technical Support"
        ACCOUNT = "account", "Account Related"
        PARTNERSHIP = "partnership", "Partnership / Business"
        FEEDBACK = "feedback", "Feedback / Suggestions"
        REPORT = "report", "Report an Issue"
        OTHER = "other", "Other"

    user_type = models.CharField(max_length=20, choices=UserType.choices, default=UserType.VISITOR)
    inquiry_type = models.CharField(max_length=20, choices=InquiryType.choices, default=InquiryType.GENERAL)
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contact_messages_sent",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.full_name}: {self.subject}"
