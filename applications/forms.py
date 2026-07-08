from django import forms

from applications.models import Application, Interview
from applications.services import ALLOWED_TRANSITIONS
from core.forms import BootstrapFormMixin


class ApplicationForm(BootstrapFormMixin, forms.ModelForm):
    """FR-030: job seeker applies to a job.

    Only exposes cover_letter — resume is auto-selected by the service layer
    from the seeker's active resume (per docs/08 rationale).
    """

    class Meta:
        model = Application
        fields = ["cover_letter"]
        widgets = {
            "cover_letter": forms.Textarea(
                attrs={
                    "rows": 6,
                    "placeholder": "Optional — tell the employer why you're a good fit.",
                }
            ),
        }
        labels = {"cover_letter": "Cover letter (optional)"}


class ApplicationStatusForm(BootstrapFormMixin, forms.Form):
    """FR-034: employer changes application status (shortlist/reject/etc).

    Choices are dynamically restricted to legal next states from the current
    status — no reason to show 'hired' in a dropdown when the app is 'submitted'.
    """

    new_status = forms.ChoiceField(label="New status")

    def __init__(self, *args, application, **kwargs):
        super().__init__(*args, **kwargs)
        self.application = application
        allowed = ALLOWED_TRANSITIONS.get(application.status, set())
        # Build choices in the order defined by Application.Status to keep the UI consistent.
        choices = [
            (value, label) for value, label in Application.Status.choices if value in allowed
        ]
        self.fields["new_status"].choices = choices
        if not choices:
            # Terminal state — form is inert. Views shouldn't render it, but
            # guard here too so an accidental POST doesn't sneak through.
            self.fields["new_status"].disabled = True

    def clean_new_status(self):
        new_status = self.cleaned_data["new_status"]
        allowed = ALLOWED_TRANSITIONS.get(self.application.status, set())
        if new_status not in allowed:
            raise forms.ValidationError(
                f"Cannot transition from '{self.application.status}' to '{new_status}'."
            )
        return new_status


class InterviewForm(BootstrapFormMixin, forms.ModelForm):
    """FR-035: employer schedules an interview.

    Model-level validator (validate_future_datetime) enforces the future check.
    """

    class Meta:
        model = Interview
        fields = ["scheduled_at", "mode", "location_or_link", "notes"]
        widgets = {
            "scheduled_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
            "notes": forms.Textarea(attrs={"rows": 4}),
            "location_or_link": forms.TextInput(
                attrs={"placeholder": "Full address (on-site) or meeting URL (remote)"}
            ),
        }
        labels = {
            "scheduled_at": "Date & time",
            "mode": "Interview mode",
            "location_or_link": "Location or meeting link",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Lets the datetime-local widget round-trip an existing value on UpdateView reuse.
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]
