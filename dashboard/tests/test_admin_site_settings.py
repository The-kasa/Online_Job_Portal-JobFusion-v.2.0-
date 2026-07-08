"""M10 Phase 2 — Site settings singleton."""

from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import make_admin, make_employer, make_seeker
from core.models import SiteSettings


class SiteSettingsPermissionTests(TestCase):
    def test_admin_gets_200(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_site_settings"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        from accounts.models import User

        superuser = User.objects.create_superuser(
            username="plain_superuser_ss", email="psss@example.com", password="Pass1234!"
        )
        self.assertNotEqual(superuser.role, User.Role.ADMIN)
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_site_settings"))
        self.assertEqual(response.status_code, 403)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_site_settings"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_site_settings"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected(self):
        response = self.client.get(reverse("dashboard:admin_site_settings"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class SiteSettingsSingletonTests(TestCase):
    def test_load_creates_row_if_missing(self):
        self.assertEqual(SiteSettings.objects.count(), 0)
        settings = SiteSettings.load()
        self.assertEqual(settings.pk, 1)
        self.assertEqual(SiteSettings.objects.count(), 1)

    def test_load_returns_same_row_on_repeat_calls(self):
        first = SiteSettings.load()
        first.site_name = "Changed"
        first.save()
        second = SiteSettings.load()
        self.assertEqual(second.site_name, "Changed")
        self.assertEqual(SiteSettings.objects.count(), 1)

    def test_save_always_pins_pk_to_1(self):
        settings = SiteSettings(pk=999, site_name="Should Be Pinned")
        settings.save()
        self.assertEqual(settings.pk, 1)
        self.assertEqual(SiteSettings.objects.count(), 1)

    def test_delete_is_a_no_op(self):
        settings = SiteSettings.load()
        settings.delete()
        self.assertEqual(SiteSettings.objects.count(), 1)


class SiteSettingsUpdateViewTests(TestCase):
    def test_update_persists(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_site_settings"),
            {
                "site_name": "JobFusion Updated",
                "tagline": "New tagline",
                "contact_email": "hello@jobfusion.test",
                "contact_phone": "",
                "facebook_url": "",
                "linkedin_url": "",
                "twitter_url": "",
                "instagram_url": "",
                "allow_public_registration": "on",
                "show_salary_ranges": "on",
                "show_company_size": "on",
            },
        )
        self.assertRedirects(response, reverse("dashboard:admin_site_settings"))
        settings = SiteSettings.load()
        self.assertEqual(settings.site_name, "JobFusion Updated")
        self.assertEqual(settings.contact_email, "hello@jobfusion.test")

    def test_unchecking_toggle_persists_false(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        self.client.post(
            reverse("dashboard:admin_site_settings"),
            {
                "site_name": "JobFusion",
                "tagline": "",
                "contact_email": "",
                "contact_phone": "",
                "facebook_url": "",
                "linkedin_url": "",
                "twitter_url": "",
                "instagram_url": "",
                # allow_public_registration deliberately omitted (unchecked checkbox)
                "show_salary_ranges": "on",
                "show_company_size": "on",
            },
        )
        settings = SiteSettings.load()
        self.assertFalse(settings.allow_public_registration)
