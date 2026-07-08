from django import forms
from django.forms.widgets import CheckboxInput

from core.models import ContactMessage


class BootstrapFormMixin:
    """Adds Bootstrap 5 widget classes to every field automatically, so
    individual app forms don't repeat this boilerplate. Shared in core
    because every app's forms need it (docs/07_architecture.md)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-check-input" if isinstance(field.widget, CheckboxInput) else "form-control"
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} {css_class}".strip()


class ContactForm(BootstrapFormMixin, forms.ModelForm):
    """Public Contact Us form (M10 redesign).

    user_type/inquiry_type both have model defaults and blank=False, so
    Django's ModelForm gives them a pre-selected dropdown with no blank
    option (Field.formfield() only adds a blank choice when blank=True
    or there's no default) — verified rather than assumed, so no
    clean_user_type/clean_inquiry_type "please select" validators are
    needed here.
    """

    class Meta:
        model = ContactMessage
        fields = ["user_type", "inquiry_type", "full_name", "email", "phone", "subject", "message"]
        widgets = {
            "full_name": forms.TextInput(attrs={"placeholder": "Full Name"}),
            "email": forms.EmailInput(attrs={"placeholder": "Email"}),
            "phone": forms.TextInput(attrs={"placeholder": "Phone Number (optional)"}),
            "subject": forms.TextInput(attrs={"placeholder": "Subject"}),
            "message": forms.Textarea(attrs={"rows": 5, "placeholder": "Your message here"}),
        }
        labels = {
            "user_type": "",
            "inquiry_type": "",
            "full_name": "",
            "email": "",
            "phone": "",
            "subject": "",
            "message": "",
        }

    def clean_full_name(self):
        full_name = self.cleaned_data["full_name"].strip()
        if len(full_name) < 2:
            raise forms.ValidationError("Please enter your full name.")
        return full_name

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        if len(message) < 10:
            raise forms.ValidationError("Message must be at least 10 characters.")
        return message
