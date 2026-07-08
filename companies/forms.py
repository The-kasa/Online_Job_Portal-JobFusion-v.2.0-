from django import forms

from companies.models import Company
from core.forms import BootstrapFormMixin


class CompanyForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Company
        fields = ["name", "logo", "description", "website", "industry", "size", "address"]
