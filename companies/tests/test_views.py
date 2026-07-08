from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from companies.models import Company


class CompanyManageViewTests(TestCase):
    def setUp(self):
        self.employer = User.objects.create_user(
            username="emp1", email="emp1@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.job_seeker = User.objects.create_user(
            username="seeker1", email="seeker1@example.com", password="Pass1234!", role=User.Role.JOB_SEEKER
        )

    def test_job_seeker_cannot_manage_company(self):
        self.client.login(username="seeker1", password="Pass1234!")
        response = self.client.get(reverse("companies:manage"))
        self.assertEqual(response.status_code, 403)  # wrong role, but authenticated

    def test_employer_can_create_company(self):
        self.client.login(username="emp1", password="Pass1234!")
        response = self.client.post(
            reverse("companies:manage"),
            {"name": "Acme Corp", "description": "We make widgets."},
        )
        company = Company.objects.get(employer_profile__user=self.employer)
        self.assertRedirects(response, reverse("companies:detail", args=[company.slug]))
        self.assertEqual(company.name, "Acme Corp")

    def test_employer_editing_reuses_same_company_row(self):
        self.client.login(username="emp1", password="Pass1234!")
        self.client.post(reverse("companies:manage"), {"name": "Acme Corp"})
        self.client.post(reverse("companies:manage"), {"name": "Acme Corp Updated"})
        self.assertEqual(Company.objects.filter(employer_profile__user=self.employer).count(), 1)
        company = Company.objects.get(employer_profile__user=self.employer)
        self.assertEqual(company.name, "Acme Corp Updated")

    def test_duplicate_company_names_get_distinct_slugs(self):
        other_employer = User.objects.create_user(
            username="emp2", email="emp2@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        Company.objects.create(employer_profile=self.employer.employer_profile, name="Acme Corp")
        Company.objects.create(employer_profile=other_employer.employer_profile, name="Acme Corp")
        slugs = set(Company.objects.filter(name="Acme Corp").values_list("slug", flat=True))
        self.assertEqual(len(slugs), 2)

    def test_public_company_detail_page(self):
        company = Company.objects.create(employer_profile=self.employer.employer_profile, name="Acme Corp")
        response = self.client.get(reverse("companies:detail", args=[company.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Acme Corp")


class CompanyLogoValidationTests(TestCase):
    def setUp(self):
        self.employer = User.objects.create_user(
            username="emp3", email="emp3@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )
        self.client.login(username="emp3", password="Pass1234!")

    def test_oversized_logo_rejected(self):
        from django.conf import settings

        oversized = SimpleUploadedFile(
            "logo.png",
            b"0" * (settings.MAX_IMAGE_UPLOAD_SIZE_MB * 1024 * 1024 + 1),
            content_type="image/png",
        )
        response = self.client.post(
            reverse("companies:manage"), {"name": "Acme Corp", "logo": oversized}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Company.objects.exists())


class CompanyLogoViewTests(TestCase):
    """Rule 13/SEC-07: controlled logo download, replacing direct MEDIA_URL access."""

    def setUp(self):
        employer = User.objects.create_user(
            username="logo_dl_employer",
            email="logo_dl_employer@example.com",
            password="Pass1234!",
            role=User.Role.EMPLOYER,
        )
        self.company = Company.objects.create(employer_profile=employer.employer_profile, name="Acme Corp")

    def test_anonymous_can_access(self):
        """Logos are public — no login required, matching CompanyDetailView."""
        from django.core.files.base import ContentFile

        self.company.logo.save("logo.png", ContentFile(b"\x89PNG\r\n\x1a\nfakepng"), save=True)
        response = self.client.get(reverse("companies:company_logo", args=[self.company.slug]))
        self.assertEqual(response.status_code, 200)

    def test_nonexistent_company_returns_404(self):
        response = self.client.get(reverse("companies:company_logo", args=["does-not-exist"]))
        self.assertEqual(response.status_code, 404)

    def test_missing_logo_file_returns_404(self):
        """Company exists but has no logo uploaded."""
        response = self.client.get(reverse("companies:company_logo", args=[self.company.slug]))
        self.assertEqual(response.status_code, 404)
