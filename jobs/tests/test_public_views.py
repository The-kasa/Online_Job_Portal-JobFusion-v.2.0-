from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from companies.models import Company
from jobs.models import Job, JobCategory
from jobs.services import save_job


def make_job(company, category, title="Backend Developer", status=Job.Status.PUBLISHED, **overrides):
    defaults = {
        "company": company,
        "category": category,
        "title": title,
        "description": "desc",
        "job_type": Job.JobType.FULL_TIME,
        "experience_level": Job.ExperienceLevel.MID,
        "location": "Kathmandu",
        "deadline": timezone.localdate() + timedelta(days=30),
        "status": status,
    }
    defaults.update(overrides)
    return Job.objects.create(**defaults)


class JobSearchTests(TestCase):
    def setUp(self):
        employer = User.objects.create_user(
            username="emp1", email="emp1@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.company = Company.objects.create(employer_profile=employer.employer_profile, name="Acme Corp")
        self.category = JobCategory.objects.create(name="Engineering")
        self.other_category = JobCategory.objects.create(name="Design")

    def test_only_published_non_expired_jobs_listed(self):
        make_job(self.company, self.category, title="Published Job", status=Job.Status.PUBLISHED)
        make_job(self.company, self.category, title="Draft Job", status=Job.Status.DRAFT)
        make_job(
            self.company,
            self.category,
            title="Expired Job",
            status=Job.Status.PUBLISHED,
            deadline=timezone.localdate() - timedelta(days=1),
        )
        response = self.client.get(reverse("jobs:list"))
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Published Job"])

    def test_keyword_filter(self):
        make_job(self.company, self.category, title="Backend Developer")
        make_job(self.company, self.category, title="Frontend Developer")
        response = self.client.get(reverse("jobs:list"), {"q": "Backend"})
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Backend Developer"])

    def test_category_filter(self):
        make_job(self.company, self.category, title="Engineering Job")
        make_job(self.company, self.other_category, title="Design Job")
        response = self.client.get(reverse("jobs:list"), {"category": self.other_category.pk})
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Design Job"])

    def test_remote_filter(self):
        make_job(self.company, self.category, title="Remote Job", is_remote=True)
        make_job(self.company, self.category, title="Onsite Job", is_remote=False)
        response = self.client.get(reverse("jobs:list"), {"is_remote": "on"})
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Remote Job"])

    def test_location_filter(self):
        make_job(self.company, self.category, title="Kathmandu Job", location="Kathmandu")
        make_job(self.company, self.category, title="Pokhara Job", location="Pokhara")
        response = self.client.get(reverse("jobs:list"), {"location": "Pokhara"})
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Pokhara Job"])

    def test_job_type_filter(self):
        make_job(
            self.company, self.category, title="Full Time Job", job_type=Job.JobType.FULL_TIME
        )
        make_job(
            self.company, self.category, title="Part Time Job", job_type=Job.JobType.PART_TIME
        )
        response = self.client.get(reverse("jobs:list"), {"job_type": Job.JobType.PART_TIME})
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Part Time Job"])

    def test_experience_level_filter(self):
        make_job(
            self.company,
            self.category,
            title="Entry Job",
            experience_level=Job.ExperienceLevel.ENTRY,
        )
        make_job(
            self.company,
            self.category,
            title="Senior Job",
            experience_level=Job.ExperienceLevel.SENIOR,
        )
        response = self.client.get(
            reverse("jobs:list"), {"experience_level": Job.ExperienceLevel.SENIOR}
        )
        titles = [job.title for job in response.context["jobs"]]
        self.assertEqual(titles, ["Senior Job"])


class JobDetailTests(TestCase):
    def setUp(self):
        self.employer = User.objects.create_user(
            username="emp2", email="emp2@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.company = Company.objects.create(
            employer_profile=self.employer.employer_profile, name="Acme Corp"
        )
        self.category = JobCategory.objects.create(name="Engineering")

    def test_published_job_visible_to_public(self):
        job = make_job(self.company, self.category, status=Job.Status.PUBLISHED)
        response = self.client.get(reverse("jobs:detail", args=[job.slug]))
        self.assertEqual(response.status_code, 200)

    def test_draft_job_not_visible_to_public(self):
        job = make_job(self.company, self.category, status=Job.Status.DRAFT)
        response = self.client.get(reverse("jobs:detail", args=[job.slug]))
        self.assertEqual(response.status_code, 404)

    def test_draft_job_visible_to_owning_employer(self):
        job = make_job(self.company, self.category, status=Job.Status.DRAFT)
        self.client.login(username="emp2", password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", args=[job.slug]))
        self.assertEqual(response.status_code, 200)

    def test_viewing_published_job_increments_views_count(self):
        job = make_job(self.company, self.category, status=Job.Status.PUBLISHED)
        self.client.get(reverse("jobs:detail", args=[job.slug]))
        self.client.get(reverse("jobs:detail", args=[job.slug]))
        job.refresh_from_db()
        self.assertEqual(job.views_count, 2)


class JobListViewSavedJobIdsTests(TestCase):
    """M8b-i integration point (Phase 3): saved_job_ids context var."""

    def setUp(self):
        self.employer = User.objects.create_user(
            username="emp3", email="emp3@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.company = Company.objects.create(
            employer_profile=self.employer.employer_profile, name="Acme Corp"
        )
        self.category = JobCategory.objects.create(name="Engineering")

    def test_saved_job_ids_contains_saved_job_for_seeker(self):
        job = make_job(self.company, self.category, status=Job.Status.PUBLISHED)
        seeker = User.objects.create_user(
            username="jl_seeker", email="jl_seeker@example.com", password="Pass1234!",
            role=User.Role.JOB_SEEKER,
        )
        save_job(job_seeker=seeker.job_seeker_profile, job=job)

        self.client.login(username="jl_seeker", password="Pass1234!")
        response = self.client.get(reverse("jobs:list"))
        self.assertEqual(response.context["saved_job_ids"], {job.pk})

    def test_saved_job_ids_empty_for_anonymous(self):
        make_job(self.company, self.category, status=Job.Status.PUBLISHED)
        response = self.client.get(reverse("jobs:list"))
        self.assertEqual(response.context["saved_job_ids"], set())
