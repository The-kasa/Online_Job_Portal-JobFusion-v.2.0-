from django import forms
from django.test import TestCase

from applications.forms import ApplicationStatusForm
from applications.models import Application
from applications.tests.factories import make_application


class ApplicationStatusFormTests(TestCase):
    """Rule 13 gap closure: ApplicationStatusForm's terminal-state guard and
    clean_new_status()'s illegal-transition rejection."""

    def test_terminal_status_disables_field(self):
        application = make_application(status=Application.Status.HIRED)
        form = ApplicationStatusForm(application=application)
        self.assertEqual(list(form.fields["new_status"].choices), [])
        self.assertTrue(form.fields["new_status"].disabled)

    def test_non_terminal_status_enables_field_with_choices(self):
        application = make_application(status=Application.Status.SUBMITTED)
        form = ApplicationStatusForm(application=application)
        self.assertFalse(form.fields["new_status"].disabled)
        self.assertGreater(len(form.fields["new_status"].choices), 0)

    def test_illegal_choice_value_rejected_by_field_itself(self):
        """
        HIRED isn't in the dynamically-built choices for a SUBMITTED
        application, so Django's own ChoiceField validation rejects it
        before clean_new_status() ever runs.
        """
        application = make_application(status=Application.Status.SUBMITTED)
        form = ApplicationStatusForm(
            data={"new_status": Application.Status.HIRED}, application=application
        )
        self.assertFalse(form.is_valid())
        self.assertIn("new_status", form.errors)

    def test_clean_new_status_rejects_illegal_transition_directly(self):
        """
        Rule 13 gap closure: clean_new_status()'s own ValidationError branch.

        The choices list is built directly from ALLOWED_TRANSITIONS, so no
        real POST can ever supply a syntactically-valid choice that
        clean_new_status() would then reject — the ChoiceField's own
        validation always catches it first (see the test above). This is
        defense-in-depth, not dead code: it protects against choices ever
        being built from a different/stale source in the future. Testing it
        means calling the method directly, bypassing full_clean(), which is
        the standard way to unit-test a clean_<field>() method in isolation.
        """
        application = make_application(status=Application.Status.SUBMITTED)
        form = ApplicationStatusForm(data={"new_status": "under_review"}, application=application)
        self.assertTrue(form.is_valid(), form.errors)
        form.cleaned_data["new_status"] = Application.Status.HIRED
        with self.assertRaises(forms.ValidationError):
            form.clean_new_status()

    def test_legal_transition_accepted(self):
        application = make_application(status=Application.Status.SUBMITTED)
        form = ApplicationStatusForm(
            data={"new_status": Application.Status.UNDER_REVIEW}, application=application
        )
        self.assertTrue(form.is_valid(), form.errors)
