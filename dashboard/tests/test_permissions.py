from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import make_admin, make_employer, make_seeker


class JobSeekerDashboardPermissionTests(TestCase):
    def test_seeker_gets_200(self):
        """NFR-SEC-05: correct role, own dashboard -> 200."""
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertEqual(response.status_code, 200)

    def test_employer_gets_403(self):
        """Wrong role, authenticated -> 403 (not redirect)."""
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_403(self):
        """Wrong role, authenticated -> 403."""
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login_with_next_param(self):
        """LoginRequiredMixin behavior, next=/dashboard/seeker/."""
        response = self.client.get(reverse("dashboard:job_seeker"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        self.assertIn("next=/dashboard/seeker/", response.url)


class EmployerDashboardPermissionTests(TestCase):
    def test_approved_employer_gets_200(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertEqual(response.status_code, 200)

    def test_unapproved_employer_redirected_to_pending(self):
        """Defense-in-depth: dispatcher would've routed to pending, but
        direct URL access to /dashboard/employer/ must also redirect."""
        employer = make_employer(with_approved_company=False)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertRedirects(response, reverse("dashboard:employer_pending"))

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_403(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:employer"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class EmployerPendingPermissionTests(TestCase):
    def test_unapproved_employer_gets_200(self):
        employer = make_employer(with_approved_company=False)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer_pending"))
        self.assertEqual(response.status_code, 200)

    def test_approved_employer_can_also_view_pending_page(self):
        """Not blocked — the page has no sensitive content, and approved
        employers might reach it via bookmark. Don't error, just show."""
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer_pending"))
        self.assertEqual(response.status_code, 200)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:employer_pending"))
        self.assertEqual(response.status_code, 403)


class AdminDashboardPermissionTests(TestCase):
    def test_admin_gets_200(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        """Rule 9 verification: is_superuser is NOT sufficient for admin
        dashboard access. Only role='admin' passes AdminRequiredMixin."""
        from accounts.models import User

        superuser = User.objects.create_superuser(
            username="plain_superuser", email="ps@example.com", password="Pass1234!"
        )
        # create_superuser does not set role — confirm it's blank, not admin.
        self.assertNotEqual(superuser.role, User.Role.ADMIN)
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 403)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected(self):
        response = self.client.get(reverse("dashboard:admin_home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class DispatcherTests(TestCase):
    def test_dispatcher_routes_seeker_to_seeker_dashboard(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(response, reverse("dashboard:job_seeker"))

    def test_dispatcher_routes_approved_employer_to_employer_dashboard(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(response, reverse("dashboard:employer"))

    def test_dispatcher_routes_unapproved_employer_to_pending(self):
        employer = make_employer(with_approved_company=False)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(response, reverse("dashboard:employer_pending"))

    def test_dispatcher_routes_admin_to_admin_dashboard(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(response, reverse("dashboard:admin_home"))

    def test_dispatcher_routes_anonymous_to_login(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_dispatcher_defensive_fallback_no_role(self):
        """Edge case: user with an unrecognized/blank role. Should redirect
        to accounts:login, not crash — Rule 9: no is_superuser special-case."""
        from accounts.models import User

        blank_role_user = User.objects.create_user(
            username="blank_role_user", email="br@example.com", password="Pass1234!", is_active=True
        )
        self.assertEqual(blank_role_user.role, "")
        self.client.login(username=blank_role_user.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(response, reverse("accounts:login"))
