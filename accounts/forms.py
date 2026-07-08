from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from accounts.models import (
    Certificate,
    Education,
    EmployerProfile,
    Experience,
    JobSeekerProfile,
    Resume,
    User,
)
from companies.models import Company
from core.forms import BootstrapFormMixin


class RegistrationForm(BootstrapFormMixin, UserCreationForm):
    """Registration for Job Seeker or Employer only — Admin accounts are never
    self-registered (created via createsuperuser / the admin app)."""

    email = forms.EmailField(required=True)
    role = forms.ChoiceField(
        choices=[
            (User.Role.JOB_SEEKER, "Job Seeker"),
            (User.Role.EMPLOYER, "Employer"),
        ]
    )

    # M10: company fields, required only when role=employer (validated in
    # clean() below). company_industry is a plain CharField, not a
    # ChoiceField — Company.industry is a freeform CharField on the model
    # (no Company.Industry choices class exists), so the form mirrors the
    # model rather than inventing an enum that isn't there. The full
    # Company record (logo, description, website, address) is still
    # completed later via companies.forms.CompanyForm / CompanyManageView —
    # registration only captures the minimum needed to create the row.
    company_name = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g. Tech Solutions Nepal"}),
    )
    company_industry = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g. Information Technology"}),
    )
    company_size = forms.ChoiceField(
        choices=[("", "-- Select Size --")] + list(Company.Size.choices),
        required=False,
    )

    class Meta:
        model = User
        fields = ["username", "email", "role", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("role") == User.Role.EMPLOYER:
            required_fields = {
                "company_name": "Company name is required for employers.",
                "company_industry": "Please enter an industry.",
                "company_size": "Please select a company size.",
            }
            for field, message in required_fields.items():
                if not cleaned_data.get(field):
                    self.add_error(field, message)
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = self.cleaned_data["role"]
        if commit:
            user.save()
        return user


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    remember_me = forms.BooleanField(required=False, initial=True)


class JobSeekerProfileForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = JobSeekerProfile
        fields = ["photo", "bio", "address", "date_of_birth", "skills"]
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "skills": forms.SelectMultiple,
        }


class EmployerProfileForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = EmployerProfile
        fields = ["position"]


class EducationForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Education
        fields = ["institution", "degree", "field_of_study", "start_date", "end_date", "currently_studying"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get("currently_studying") and not cleaned_data.get("end_date"):
            self.add_error("end_date", "Provide an end date, or check 'currently studying'.")
        return cleaned_data


class ExperienceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Experience
        fields = [
            "company_name",
            "job_title",
            "start_date",
            "end_date",
            "currently_working",
            "description",
        ]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get("currently_working") and not cleaned_data.get("end_date"):
            self.add_error("end_date", "Provide an end date, or check 'currently working'.")
        return cleaned_data


class CertificateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Certificate
        fields = ["title", "issuer", "issue_date", "credential_url", "file"]
        widgets = {"issue_date": forms.DateInput(attrs={"type": "date"})}


class ResumeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Resume
        fields = ["file"]
