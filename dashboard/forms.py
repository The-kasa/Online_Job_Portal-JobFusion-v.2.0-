"""
Forms for M7 admin moderation UI.

Every form inherits from BootstrapFormMixin first, then the appropriate
Django form base. Business-rule validation lives in the service layer
(accounts/services.py, jobs/services.py); forms only handle
presentation-layer validation (whitespace-only reasons, max_length,
required fields).

FR-053 (approve/reject employer), FR-054 (approve/reject/suspend job),
FR-055 (suspend/reactivate user), FR-056 (category CRUD).
"""

from django import forms

from core.forms import BootstrapFormMixin
from core.models import SiteSettings, Skill
from jobs.models import JobCategory


# ─── Confirmation-only forms (no fields — CSRF-protected POST guards) ───


class ApproveEmployerForm(BootstrapFormMixin, forms.Form):
    """FR-053. No fields — a POST-with-CSRF-token is sufficient to
    confirm the action. The view enforces role + guard state."""


class ApproveJobForm(BootstrapFormMixin, forms.Form):
    """FR-054. Same pattern as ApproveEmployerForm."""


class ReactivateUserForm(BootstrapFormMixin, forms.Form):
    """FR-055. Same pattern."""


# ─── Reason-bearing forms ─────────────────────────────────────


def _validate_reason(value):
    """Shared validation for reason fields: reject empty and whitespace-only.

    A plain module-level function, not a mixin (Rule 12 applied
    preemptively here too) — one line of shared validation across 4 form
    classes doesn't warrant inheritance machinery. The service layer also
    validates non-emptiness; this is a presentation-layer belt-and-braces
    check that surfaces the error inline with the field rather than as a
    top-level messages.error().
    """
    if not value or not value.strip():
        raise forms.ValidationError("A reason is required.")
    return value.strip()


class RejectEmployerForm(BootstrapFormMixin, forms.Form):
    """FR-053."""

    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": (
                    "Explain why this employer registration is being rejected. "
                    "The reason is recorded for audit purposes."
                ),
            }
        ),
        label="Rejection reason",
    )

    def clean_reason(self):
        return _validate_reason(self.cleaned_data.get("reason"))


class RejectJobForm(BootstrapFormMixin, forms.Form):
    """FR-054."""

    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": (
                    "Explain why this job posting is being rejected. "
                    "The employer will see this reason on their job page."
                ),
            }
        ),
        label="Rejection reason",
    )

    def clean_reason(self):
        return _validate_reason(self.cleaned_data.get("reason"))


class SuspendJobForm(BootstrapFormMixin, forms.Form):
    """FR-054."""

    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": (
                    "Explain why this published job is being suspended. "
                    "The employer will see this reason on their job page."
                ),
            }
        ),
        label="Suspension reason",
    )

    def clean_reason(self):
        return _validate_reason(self.cleaned_data.get("reason"))


class SuspendUserForm(BootstrapFormMixin, forms.Form):
    """FR-055."""

    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": (
                    "Explain why this user account is being suspended. "
                    "The reason is recorded for audit purposes."
                ),
            }
        ),
        label="Suspension reason",
    )

    def clean_reason(self):
        return _validate_reason(self.cleaned_data.get("reason"))


# ─── Category CRUD (FR-056) ───────────────────────────────────


class JobCategoryForm(BootstrapFormMixin, forms.ModelForm):
    """FR-056. Handles both create and update.

    slug is optional in the form — if left blank, the model's save()
    auto-generates it from the name (matches M4's slug convention on
    Job/Company). If provided, the model save uses it verbatim (with
    uniqueness validation via unique=True at DB level).
    """

    class Meta:
        model = JobCategory
        fields = ["name", "slug", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "slug": forms.TextInput(
                attrs={"placeholder": "Leave blank to auto-generate from name"}
            ),
        }
        help_texts = {
            "slug": (
                "Optional — leave blank to auto-generate. "
                "URL-safe identifier used in category filters."
            ),
        }

    def clean_name(self):
        name = self.cleaned_data.get("name", "").strip()
        if not name:
            raise forms.ValidationError("Category name is required.")
        return name


# ─── M10 Phase 2 — Announcements ──────────────────────────────


class AnnouncementForm(BootstrapFormMixin, forms.Form):
    """Admin broadcast to all users, or one role. See
    dashboard.views.AnnouncementCreateView for the fan-out logic."""

    title = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Announcement title"}),
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 5, "placeholder": "Your message to users..."}),
    )
    audience = forms.ChoiceField(
        choices=[
            ("all", "All Users"),
            ("job_seeker", "Job Seekers Only"),
            ("employer", "Employers Only"),
        ],
        widget=forms.RadioSelect(),
        initial="all",
    )

    def clean_title(self):
        title = self.cleaned_data.get("title", "").strip()
        if not title:
            raise forms.ValidationError("Title is required.")
        return title

    def clean_message(self):
        message = self.cleaned_data.get("message", "").strip()
        if not message:
            raise forms.ValidationError("Message is required.")
        return message


# ─── M10 Phase 2 — Skills ──────────────────────────────────────


class SkillForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Skill
        fields = ["name"]

    def clean_name(self):
        name = self.cleaned_data.get("name", "").strip()
        if not name:
            raise forms.ValidationError("Skill name is required.")
        return name


# ─── M10 Phase 2 — Site settings ───────────────────────────────


class SiteSettingsForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = [
            "site_name",
            "tagline",
            "contact_email",
            "contact_phone",
            "facebook_url",
            "linkedin_url",
            "twitter_url",
            "instagram_url",
            "allow_public_registration",
            "show_salary_ranges",
            "show_company_size",
        ]
