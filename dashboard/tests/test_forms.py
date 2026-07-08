from django import forms
from django.test import TestCase

from dashboard.forms import JobCategoryForm, RejectEmployerForm, SuspendUserForm, _validate_reason


class ValidateReasonTests(TestCase):
    """
    Rule 13 gap closure: _validate_reason()'s whitespace-only rejection.

    A whitespace-only string submitted through any of the 4 reason-bearing
    forms never actually reaches this function's own raise branch: Django's
    CharField defaults to strip=True, so "   " is stripped to "" and
    rejected by the field's own required=True check before clean_reason()
    ever runs (verified directly — form.is_valid() reports "This field is
    required.", not this function's message). This is defense-in-depth,
    not dead code (see its own docstring), so it's tested by calling the
    plain function directly rather than pretending a form-level trigger
    exists.
    """

    def test_whitespace_only_value_rejected(self):
        with self.assertRaises(forms.ValidationError):
            _validate_reason("   ")

    def test_empty_value_rejected(self):
        with self.assertRaises(forms.ValidationError):
            _validate_reason("")

    def test_valid_value_returned_stripped(self):
        self.assertEqual(_validate_reason("  Policy violation  "), "Policy violation")

    def test_valid_reason_accepted_through_a_real_form(self):
        form = SuspendUserForm(data={"reason": "  Policy violation  "})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["reason"], "Policy violation")

    def test_whitespace_only_reason_rejected_by_the_field_itself(self):
        """CharField's own required check catches this before clean_reason() runs."""
        form = RejectEmployerForm(data={"reason": "   "})
        self.assertFalse(form.is_valid())
        self.assertIn("reason", form.errors)


class JobCategoryFormTests(TestCase):
    """Rule 13 gap closure: JobCategoryForm.clean_name()'s empty-name rejection.

    Same defense-in-depth shape as _validate_reason above: CharField's own
    strip=True + required=True already reject a whitespace-only name before
    clean_name() runs (verified directly). Tested by calling clean_name()
    directly after tampering cleaned_data, bypassing full_clean() — the
    same technique used for ApplicationStatusForm.clean_new_status() and
    ExperienceForm.clean() elsewhere in this milestone's test additions.
    """

    def test_clean_name_rejects_empty_name_directly(self):
        form = JobCategoryForm(data={"name": "Engineering", "slug": "", "description": ""})
        self.assertTrue(form.is_valid(), form.errors)
        form.cleaned_data["name"] = ""
        with self.assertRaises(forms.ValidationError):
            form.clean_name()

    def test_whitespace_only_name_rejected_by_the_field_itself(self):
        form = JobCategoryForm(data={"name": "   ", "slug": "", "description": ""})
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_valid_name_accepted(self):
        form = JobCategoryForm(data={"name": "Engineering", "slug": "", "description": ""})
        self.assertTrue(form.is_valid(), form.errors)
