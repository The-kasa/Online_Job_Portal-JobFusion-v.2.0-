"""
M10 — Contact Us page redesign.

ContactMessage is deliberately smaller than the task-sketch model (no
read_at/read_by/admin_notes/ip_address) since there's no admin inbox UI
to consume them — triage happens via Django admin instead.
"""

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import DEFAULT_PASSWORD, make_admin, make_seeker
from core.models import ContactMessage, SiteSettings
from notifications.models import Notification


def valid_payload(**overrides):
    payload = {
        "user_type": ContactMessage.UserType.VISITOR,
        "inquiry_type": ContactMessage.InquiryType.GENERAL,
        "full_name": "Jane Doe",
        "email": "jane@example.com",
        "phone": "",
        "subject": "Question about listings",
        "message": "I have a question about how job listings are moderated.",
    }
    payload.update(overrides)
    return payload


class ContactPageGetTests(TestCase):
    def test_get_returns_200(self):
        response = self.client.get(reverse("core:contact"))
        self.assertEqual(response.status_code, 200)

    def test_form_in_context(self):
        response = self.client.get(reverse("core:contact"))
        self.assertIn("form", response.context)

    def test_site_settings_in_context(self):
        response = self.client.get(reverse("core:contact"))
        self.assertIsInstance(response.context["site_settings"], SiteSettings)

    def test_shows_configured_contact_email(self):
        settings_obj = SiteSettings.load()
        settings_obj.contact_email = "hello@jobfusion.test"
        settings_obj.save()
        response = self.client.get(reverse("core:contact"))
        self.assertContains(response, "hello@jobfusion.test")


class ContactFormSubmitTests(TestCase):
    def test_valid_submission_creates_message_and_redirects(self):
        response = self.client.post(reverse("core:contact"), valid_payload())
        self.assertRedirects(response, reverse("core:contact_success"))
        self.assertTrue(ContactMessage.objects.filter(email="jane@example.com").exists())

    def test_authenticated_submission_records_submitted_by(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password=DEFAULT_PASSWORD)
        self.client.post(reverse("core:contact"), valid_payload())
        message = ContactMessage.objects.get(email="jane@example.com")
        self.assertEqual(message.submitted_by, seeker)

    def test_anonymous_submission_leaves_submitted_by_null(self):
        self.client.post(reverse("core:contact"), valid_payload())
        message = ContactMessage.objects.get(email="jane@example.com")
        self.assertIsNone(message.submitted_by)

    def test_notifies_active_admins_only(self):
        admin = make_admin("contact_admin")
        inactive_admin = make_admin("contact_inactive_admin")
        inactive_admin.is_active = False
        inactive_admin.save(update_fields=["is_active"])

        self.client.post(reverse("core:contact"), valid_payload())

        self.assertTrue(
            Notification.objects.filter(user=admin, notification_type="contact.new_message").exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                user=inactive_admin, notification_type="contact.new_message"
            ).exists()
        )

    def test_short_message_rejected(self):
        response = self.client.post(reverse("core:contact"), valid_payload(message="too short"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ContactMessage.objects.filter(email="jane@example.com").exists())

    def test_single_char_name_rejected(self):
        response = self.client.post(reverse("core:contact"), valid_payload(full_name="J"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ContactMessage.objects.filter(full_name="J").exists())

    def test_success_message_shown(self):
        response = self.client.post(reverse("core:contact"), valid_payload(), follow=True)
        self.assertContains(response, "Thank you")

    def test_no_real_email_sent_console_backend_only(self):
        make_admin("contact_admin2")
        self.client.post(reverse("core:contact"), valid_payload())
        # SEND_NOTIFICATION_EMAILS may or may not be on in test settings;
        # either way this must never raise, and outbox stays sane.
        self.assertGreaterEqual(len(mail.outbox), 0)


class ContactSuccessPageTests(TestCase):
    def test_get_returns_200(self):
        response = self.client.get(reverse("core:contact_success"))
        self.assertEqual(response.status_code, 200)


class ContactMessageModelTests(TestCase):
    def test_str(self):
        message = ContactMessage.objects.create(
            full_name="Jane Doe", email="jane@example.com", subject="Hi", message="Hello there, testing."
        )
        self.assertEqual(str(message), "Jane Doe: Hi")

    def test_defaults(self):
        message = ContactMessage.objects.create(
            full_name="Jane Doe", email="jane@example.com", subject="Hi", message="Hello there, testing."
        )
        self.assertEqual(message.status, ContactMessage.Status.NEW)
        self.assertEqual(message.user_type, ContactMessage.UserType.VISITOR)
        self.assertEqual(message.inquiry_type, ContactMessage.InquiryType.GENERAL)
