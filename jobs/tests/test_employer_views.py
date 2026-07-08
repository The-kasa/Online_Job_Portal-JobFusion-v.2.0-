from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from companies.models import Company
from jobs.models import Job, JobCategory


class JobCreateGuardTests(TestCase):
    def setUp(self):
        self.employer = User.objects.create_user(
            username="emp1", email="emp1@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.category = JobCategory.objects.create(name="Engineering")
        self.client.login(username="emp1", password="Pass1234!")

    def valid_post_data(self):
        return {
            "title": "Backend Developer",
            "category": self.category.pk,
            "description": "Build things.",
            "job_type": Job.JobType.FULL_TIME,
            "experience_level": Job.ExperienceLevel.MID,
            "location": "Kathmandu",
            "deadline": timezone.localdate() + timedelta(days=30),
        }

    def test_unapproved_employer_without_company_is_blocked(self):
        response = self.client.get(reverse("jobs:create"))
        self.assertRedirects(response, reverse("accounts:account_home"))

    def test_approved_employer_without_company_redirected_to_create_company(self):
        self.employer.employer_profile.is_approved = True
        self.employer.employer_profile.save()
        response = self.client.get(reverse("jobs:create"))
        self.assertRedirects(response, reverse("companies:manage"))

    def test_approved_employer_with_company_can_create_job(self):
        self.employer.employer_profile.is_approved = True
        self.employer.employer_profile.save()
        Company.objects.create(employer_profile=self.employer.employer_profile, name="Acme Corp")
        response = self.client.post(reverse("jobs:create"), self.valid_post_data())
        self.assertRedirects(response, reverse("jobs:my_jobs"))
        job = Job.objects.get(title="Backend Developer")
        self.assertEqual(job.status, Job.Status.DRAFT)
        self.assertEqual(job.company.name, "Acme Corp")

    def test_approved_employer_with_company_can_get_create_form(self):
        """Rule 13 gap closure: the guard-passed branch of get(), not just post()."""
        self.employer.employer_profile.is_approved = True
        self.employer.employer_profile.save()
        Company.objects.create(employer_profile=self.employer.employer_profile, name="Acme Corp")
        response = self.client.get(reverse("jobs:create"))
        self.assertEqual(response.status_code, 200)

    def test_unapproved_employer_post_is_blocked(self):
        """Rule 13 gap closure: the guard's POST branch, not just GET."""
        response = self.client.post(reverse("jobs:create"), self.valid_post_data())
        self.assertRedirects(response, reverse("accounts:account_home"))
        self.assertFalse(Job.objects.filter(title="Backend Developer").exists())


class JobOwnershipTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner", email="owner@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.owner.employer_profile.is_approved = True
        self.owner.employer_profile.save()
        self.owner_company = Company.objects.create(
            employer_profile=self.owner.employer_profile, name="Owner Co"
        )
        self.other = User.objects.create_user(
            username="other", email="other@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.other.employer_profile.is_approved = True
        self.other.employer_profile.save()
        Company.objects.create(employer_profile=self.other.employer_profile, name="Other Co")

        category = JobCategory.objects.create(name="Engineering")
        self.job = Job.objects.create(
            company=self.owner_company,
            category=category,
            title="Backend Developer",
            description="desc",
            job_type=Job.JobType.FULL_TIME,
            experience_level=Job.ExperienceLevel.MID,
            location="Kathmandu",
            deadline=timezone.localdate() + timedelta(days=30),
        )

    def test_other_employer_cannot_edit_job(self):
        self.client.login(username="other", password="Pass1234!")
        response = self.client.get(reverse("jobs:edit", args=[self.job.slug]))
        self.assertEqual(response.status_code, 404)

    def test_owner_can_edit_job_and_is_redirected_to_my_jobs(self):
        """Rule 13 gap closure: JobUpdateView.get_success_url()."""
        self.client.login(username="owner", password="Pass1234!")
        response = self.client.post(
            reverse("jobs:edit", args=[self.job.slug]),
            {
                "title": "Senior Backend Developer",
                "category": self.job.category_id,
                "description": "Updated description.",
                "job_type": Job.JobType.FULL_TIME,
                "experience_level": Job.ExperienceLevel.MID,
                "location": "Kathmandu",
                "deadline": timezone.localdate() + timedelta(days=30),
            },
        )
        self.assertRedirects(response, reverse("jobs:my_jobs"))
        self.job.refresh_from_db()
        self.assertEqual(self.job.title, "Senior Backend Developer")

    def test_owner_can_submit_draft_for_review(self):
        self.client.login(username="owner", password="Pass1234!")
        response = self.client.post(reverse("jobs:submit", args=[self.job.slug]))
        self.assertRedirects(response, reverse("jobs:my_jobs"))
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.PENDING_APPROVAL)

    def test_other_employer_cannot_submit_job_for_review(self):
        self.client.login(username="other", password="Pass1234!")
        response = self.client.post(reverse("jobs:submit", args=[self.job.slug]))
        self.assertEqual(response.status_code, 404)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.DRAFT)

    def test_archive_only_from_published_or_pending(self):
        self.client.login(username="owner", password="Pass1234!")
        self.client.post(reverse("jobs:archive", args=[self.job.slug]))
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.DRAFT)  # unchanged, draft can't be archived directly

        self.job.status = Job.Status.PUBLISHED
        self.job.save()
        self.client.post(reverse("jobs:archive", args=[self.job.slug]))
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.ARCHIVED)

    def test_other_employer_cannot_archive_job(self):
        """Rule 13 gap closure: JobArchiveView's Http404 for a non-owner."""
        self.job.status = Job.Status.PUBLISHED
        self.job.save()
        self.client.login(username="other", password="Pass1234!")
        response = self.client.post(reverse("jobs:archive", args=[self.job.slug]))
        self.assertEqual(response.status_code, 404)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.PUBLISHED)

    def test_submitting_already_pending_job_shows_error(self):
        """Rule 13 gap closure: JobSubmitForReviewView's status-guard message."""
        self.job.status = Job.Status.PENDING_APPROVAL
        self.job.save()
        self.client.login(username="owner", password="Pass1234!")
        response = self.client.post(reverse("jobs:submit", args=[self.job.slug]), follow=True)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.PENDING_APPROVAL)
        messages = list(response.context["messages"])
        self.assertTrue(any("draft" in str(m).lower() for m in messages))
