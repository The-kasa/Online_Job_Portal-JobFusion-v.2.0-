from django import forms

from core.forms import BootstrapFormMixin
from jobs.models import Job, JobCategory


class JobForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Job
        fields = [
            "title",
            "category",
            "description",
            "job_type",
            "salary_min",
            "salary_max",
            "experience_level",
            "location",
            "is_remote",
            "required_skills",
            "benefits",
            "deadline",
        ]
        widgets = {
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "required_skills": forms.SelectMultiple,
        }

    def clean(self):
        cleaned_data = super().clean()
        salary_min = cleaned_data.get("salary_min")
        salary_max = cleaned_data.get("salary_max")
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            self.add_error("salary_max", "Maximum salary must be greater than or equal to minimum salary.")
        return cleaned_data


class JobSearchForm(BootstrapFormMixin, forms.Form):
    SORT_CHOICES = [
        ("-created_at", "Newest first"),
        ("deadline", "Deadline soonest"),
        ("-salary_min", "Highest salary"),
    ]

    q = forms.CharField(label="Keyword", required=False)
    category = forms.ModelChoiceField(queryset=JobCategory.objects.all(), required=False)
    location = forms.CharField(required=False)
    job_type = forms.ChoiceField(choices=[("", "Any type")] + Job.JobType.choices, required=False)
    experience_level = forms.ChoiceField(
        choices=[("", "Any level")] + Job.ExperienceLevel.choices, required=False
    )
    is_remote = forms.BooleanField(required=False, label="Remote only")
    sort = forms.ChoiceField(choices=SORT_CHOICES, required=False)
