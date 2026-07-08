"""M10 Phase 2 — Admin announcements (broadcast notifications)."""

from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import make_admin, make_employer, make_seeker
from notifications.models import Notification


class AnnouncementPermissionTests(TestCase):
    def test_admin_gets_200(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_announcements"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        from accounts.models import User

        superuser = User.objects.create_superuser(
            username="plain_superuser_an", email="psan@example.com", password="Pass1234!"
        )
        self.assertNotEqual(superuser.role, User.Role.ADMIN)
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_announcements"))
        self.assertEqual(response.status_code, 403)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_announcements"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_announcements"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected(self):
        response = self.client.get(reverse("dashboard:admin_announcements"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class AnnouncementSendTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.login(username=self.admin.username, password="Pass1234!")

    def test_send_to_all_users(self):
        seeker = make_seeker("announce_seeker")
        employer = make_employer("announce_employer")

        response = self.client.post(
            reverse("dashboard:admin_announcements"),
            {"title": "Maintenance", "message": "Site down Friday", "audience": "all"},
        )
        self.assertRedirects(response, reverse("dashboard:admin_home"))

        self.assertTrue(
            Notification.objects.filter(
                user=seeker, notification_type="admin.announcement", message__icontains="Maintenance"
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=employer, notification_type="admin.announcement", message__icontains="Maintenance"
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.admin, notification_type="admin.announcement"
            ).exists()
        )

    def test_send_to_job_seekers_only(self):
        seeker = make_seeker("jsonly_seeker")
        employer = make_employer("jsonly_employer")

        self.client.post(
            reverse("dashboard:admin_announcements"),
            {"title": "For Seekers", "message": "New feature!", "audience": "job_seeker"},
        )

        self.assertTrue(
            Notification.objects.filter(user=seeker, notification_type="admin.announcement").exists()
        )
        self.assertFalse(
            Notification.objects.filter(user=employer, notification_type="admin.announcement").exists()
        )

    def test_send_to_employers_only(self):
        seeker = make_seeker("emponly_seeker")
        employer = make_employer("emponly_employer")

        self.client.post(
            reverse("dashboard:admin_announcements"),
            {"title": "For Employers", "message": "New pricing", "audience": "employer"},
        )

        self.assertTrue(
            Notification.objects.filter(user=employer, notification_type="admin.announcement").exists()
        )
        self.assertFalse(
            Notification.objects.filter(user=seeker, notification_type="admin.announcement").exists()
        )

    def test_blank_title_rejected(self):
        response = self.client.post(
            reverse("dashboard:admin_announcements"),
            {"title": "   ", "message": "Body", "audience": "all"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notification.objects.filter(notification_type="admin.announcement").exists())

    def test_blank_message_rejected(self):
        response = self.client.post(
            reverse("dashboard:admin_announcements"),
            {"title": "Title", "message": "   ", "audience": "all"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notification.objects.filter(notification_type="admin.announcement").exists())
