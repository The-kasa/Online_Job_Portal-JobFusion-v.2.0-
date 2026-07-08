from datetime import date

from django.test import TestCase

from accounts.forms import EducationForm, ExperienceForm, RegistrationForm
from accounts.models import User


class RegistrationFormTests(TestCase):
    def valid_data(self, **overrides):
        data = {
            "username": "newuser",
            "email": "new@example.com",
            "role": User.Role.JOB_SEEKER,
            "password1": "S0meStrongPass!",
            "password2": "S0meStrongPass!",
        }
        data.update(overrides)
        return data

    def test_valid_form_creates_user_with_correct_role(self):
        """
        M10: activation is no longer the form's responsibility — email
        verification (FR-002) was removed, and RegisterView now sets
        is_active/is_verified unconditionally after form.save(). In
        isolation, form.save() just produces a normal user at the model's
        own default (is_active=True), matching form.save()'s narrower job:
        create a valid user with the right email/role.
        """
        form = RegistrationForm(data=self.valid_data())
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertTrue(user.is_active)
        self.assertEqual(user.role, User.Role.JOB_SEEKER)

    def test_duplicate_email_rejected(self):
        User.objects.create_user(
            username="existing", email="new@example.com", password="pass12345", role=User.Role.EMPLOYER
        )
        form = RegistrationForm(data=self.valid_data(username="anotheruser"))
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_password_mismatch_rejected(self):
        form = RegistrationForm(data=self.valid_data(password2="Different123!"))
        self.assertFalse(form.is_valid())


class EducationFormTests(TestCase):
    """Rule 13 gap closure: EducationForm.clean()'s end_date/currently_studying guard."""

    def valid_data(self, **overrides):
        data = {
            "institution": "MIT",
            "degree": "BSc Computer Science",
            "field_of_study": "Computer Science",
            "start_date": date(2015, 1, 1),
            "end_date": date(2019, 1, 1),
            "currently_studying": False,
        }
        data.update(overrides)
        return data

    def test_missing_end_date_without_currently_studying_rejected(self):
        form = EducationForm(data=self.valid_data(end_date=""))
        self.assertFalse(form.is_valid())
        self.assertIn("end_date", form.errors)

    def test_currently_studying_without_end_date_accepted(self):
        form = EducationForm(data=self.valid_data(end_date="", currently_studying=True))
        self.assertTrue(form.is_valid(), form.errors)

    def test_end_date_provided_without_currently_studying_accepted(self):
        form = EducationForm(data=self.valid_data())
        self.assertTrue(form.is_valid(), form.errors)


class ExperienceFormTests(TestCase):
    """Rule 13 gap closure: ExperienceForm.clean()'s end_date/currently_working guard.

    Same validation shape as EducationForm.clean() above, but a distinct form
    class with its own independent clean() — Rule 12 discipline: test both,
    don't assume one covers the other."""

    def valid_data(self, **overrides):
        data = {
            "company_name": "Acme Corp",
            "job_title": "Engineer",
            "start_date": date(2020, 1, 1),
            "end_date": date(2022, 1, 1),
            "currently_working": False,
        }
        data.update(overrides)
        return data

    def test_missing_end_date_without_currently_working_rejected(self):
        form = ExperienceForm(data=self.valid_data(end_date=""))
        self.assertFalse(form.is_valid())
        self.assertIn("end_date", form.errors)

    def test_currently_working_without_end_date_accepted(self):
        form = ExperienceForm(data=self.valid_data(end_date="", currently_working=True))
        self.assertTrue(form.is_valid(), form.errors)
