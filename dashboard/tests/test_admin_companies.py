"""
M10 Phase 2 — Company management admin views.

Permission matrix (Rule 9) tested once against admin_companies (the list
view) — every Company view shares the same AdminRequiredMixin, so a full
5-state matrix per view would be redundant; CRUD-specific tests below
assume permission is already covered.
"""

from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import make_admin, make_employer, make_seeker
from companies.models import Company
from core.models import AuditLog


class CompanyListPermissionTests(TestCase):
    def test_admin_gets_200(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_companies"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        from accounts.models import User

        superuser = User.objects.create_superuser(
            username="plain_superuser_co", email="psc@example.com", password="Pass1234!"
        )
        self.assertNotEqual(superuser.role, User.Role.ADMIN)
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_companies"))
        self.assertEqual(response.status_code, 403)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_companies"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_companies"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected(self):
        response = self.client.get(reverse("dashboard:admin_companies"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class CompanyListFilterTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.login(username=self.admin.username, password="Pass1234!")

    def test_industry_filter(self):
        make_employer("emp_it")
        Company.objects.filter(name="emp_it Co").update(industry="IT")
        make_employer("emp_finance")
        Company.objects.filter(name="emp_finance Co").update(industry="Finance")

        response = self.client.get(reverse("dashboard:admin_companies"), {"industry": "IT"})
        names = [c.name for c in response.context["companies"]]
        self.assertIn("emp_it Co", names)
        self.assertNotIn("emp_finance Co", names)

    def test_approved_filter(self):
        make_employer("emp_approved", with_approved_company=True)
        pending_employer = make_employer("emp_pending", with_approved_company=False)
        pending_employer.employer_profile.is_approved = False
        pending_employer.employer_profile.save()
        Company.objects.create(employer_profile=pending_employer.employer_profile, name="Pending Co")

        response = self.client.get(reverse("dashboard:admin_companies"), {"approved": "no"})
        names = [c.name for c in response.context["companies"]]
        self.assertIn("Pending Co", names)
        self.assertNotIn("emp_approved Co", names)

    def test_search_filter(self):
        make_employer("searchable_emp")
        Company.objects.filter(name="searchable_emp Co").update(name="Acme Rockets")
        make_employer("other_emp")

        response = self.client.get(reverse("dashboard:admin_companies"), {"q": "Rockets"})
        names = [c.name for c in response.context["companies"]]
        self.assertIn("Acme Rockets", names)
        self.assertEqual(len(names), 1)


class CompanyDetailViewTests(TestCase):
    def test_shows_jobs(self):
        from applications.tests.factories import make_job, make_job_category

        admin = make_admin()
        employer = make_employer("detail_emp")
        company = Company.objects.get(employer_profile=employer.employer_profile)
        category = make_job_category()
        make_job(employer=employer, category=category, title="Detail Test Job")

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_company_detail", kwargs={"slug": company.slug}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Detail Test Job")


class CompanyUpdateViewTests(TestCase):
    def test_update_writes_audit_log(self):
        admin = make_admin()
        employer = make_employer("update_emp")
        company = Company.objects.get(employer_profile=employer.employer_profile)

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_company_edit", kwargs={"slug": company.slug}),
            {
                "name": "Renamed Co",
                "description": "",
                "website": "",
                "industry": "Healthcare",
                "size": "",
                "address": "",
            },
        )
        company.refresh_from_db()
        self.assertEqual(company.name, "Renamed Co")
        self.assertEqual(company.industry, "Healthcare")
        self.assertRedirects(
            response, reverse("dashboard:admin_company_detail", kwargs={"slug": company.slug})
        )
        self.assertTrue(
            AuditLog.objects.filter(action_type="update", model_name="Company").exists()
        )


class CompanyDeleteViewTests(TestCase):
    def test_delete_removes_company_and_writes_audit_log(self):
        admin = make_admin()
        employer = make_employer("delete_emp")
        company = Company.objects.get(employer_profile=employer.employer_profile)
        slug = company.slug

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(reverse("dashboard:admin_company_delete", kwargs={"slug": slug}))
        self.assertRedirects(response, reverse("dashboard:admin_companies"))
        self.assertFalse(Company.objects.filter(slug=slug).exists())
        self.assertTrue(AuditLog.objects.filter(action_type="delete", model_name="Company").exists())

    def test_delete_confirm_shows_job_count(self):
        from applications.tests.factories import make_job, make_job_category

        admin = make_admin()
        employer = make_employer("delete_emp2")
        company = Company.objects.get(employer_profile=employer.employer_profile)
        category = make_job_category()
        make_job(employer=employer, category=category)

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_company_delete", kwargs={"slug": company.slug}))
        self.assertEqual(response.context["job_count"], 1)
