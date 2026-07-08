from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from companies.models import Company
from jobs.models import Job, JobCategory


def make_company(username="emp1"):
    user = User.objects.create_user(
        username=username, email=f"{username}@example.com", password="Pass1234!", role=User.Role.EMPLOYER
    )
    return Company.objects.create(employer_profile=user.employer_profile, name="Acme Corp")


class JobSlugTests(TestCase):
    def test_duplicate_titles_get_distinct_slugs(self):
        company = make_company()
        category = JobCategory.objects.create(name="Engineering")
        deadline = timezone.localdate() + timedelta(days=30)
        job1 = Job.objects.create(
            company=company,
            category=category,
            title="Backend Developer",
            description="desc",
            job_type=Job.JobType.FULL_TIME,
            experience_level=Job.ExperienceLevel.MID,
            location="Kathmandu",
            deadline=deadline,
        )
        job2 = Job.objects.create(
            company=company,
            category=category,
            title="Backend Developer",
            description="desc",
            job_type=Job.JobType.FULL_TIME,
            experience_level=Job.ExperienceLevel.MID,
            location="Kathmandu",
            deadline=deadline,
        )
        self.assertNotEqual(job1.slug, job2.slug)

    def test_is_expired_property(self):
        company = make_company("emp2")
        category = JobCategory.objects.create(name="Design")
        past_job = Job(
            company=company,
            category=category,
            title="Old Job",
            description="desc",
            job_type=Job.JobType.FULL_TIME,
            experience_level=Job.ExperienceLevel.ENTRY,
            location="Remote",
            deadline=timezone.localdate() - timedelta(days=1),
        )
        self.assertTrue(past_job.is_expired)

    def test_str_returns_title(self):
        company = make_company("emp3")
        category = JobCategory.objects.create(name="Marketing")
        job = Job.objects.create(
            company=company,
            category=category,
            title="Growth Marketer",
            description="desc",
            job_type=Job.JobType.FULL_TIME,
            experience_level=Job.ExperienceLevel.MID,
            location="Remote",
            deadline=timezone.localdate() + timedelta(days=30),
        )
        self.assertEqual(str(job), "Growth Marketer")
