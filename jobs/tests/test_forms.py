from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from jobs.forms import JobForm
from jobs.models import Job, JobCategory


class JobFormTests(TestCase):
    def setUp(self):
        self.category = JobCategory.objects.create(name="Engineering")

    def valid_data(self, **overrides):
        data = {
            "title": "Backend Developer",
            "category": self.category.pk,
            "description": "Build things.",
            "job_type": Job.JobType.FULL_TIME,
            "experience_level": Job.ExperienceLevel.MID,
            "location": "Kathmandu",
            "deadline": timezone.localdate() + timedelta(days=30),
        }
        data.update(overrides)
        return data

    def test_valid_form(self):
        form = JobForm(data=self.valid_data())
        self.assertTrue(form.is_valid(), form.errors)

    def test_salary_min_greater_than_max_rejected(self):
        form = JobForm(data=self.valid_data(salary_min=100000, salary_max=50000))
        self.assertFalse(form.is_valid())
        self.assertIn("salary_max", form.errors)

    def test_past_deadline_rejected(self):
        form = JobForm(data=self.valid_data(deadline=timezone.localdate() - timedelta(days=1)))
        self.assertFalse(form.is_valid())
        self.assertIn("deadline", form.errors)
