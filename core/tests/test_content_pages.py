"""
M10 — Static footer content pages (were dead links: Career Advice,
Resume Tips, Success Stories, Pricing, Employer Resources, Privacy
Policy, Terms of Service, Help Center).

Public, static TemplateViews — no permission matrix needed (Rule 9
scope: only relevant when access varies by role, which it doesn't
here). One 200-check per page, plus a footer-wiring smoke test.
"""

from django.test import TestCase
from django.urls import reverse


class ContentPageGetTests(TestCase):
    def test_career_advice_returns_200(self):
        response = self.client.get(reverse("core:career_advice"))
        self.assertEqual(response.status_code, 200)

    def test_resume_tips_returns_200(self):
        response = self.client.get(reverse("core:resume_tips"))
        self.assertEqual(response.status_code, 200)

    def test_success_stories_returns_200(self):
        response = self.client.get(reverse("core:success_stories"))
        self.assertEqual(response.status_code, 200)

    def test_pricing_returns_200(self):
        response = self.client.get(reverse("core:pricing"))
        self.assertEqual(response.status_code, 200)

    def test_employer_resources_returns_200(self):
        response = self.client.get(reverse("core:employer_resources"))
        self.assertEqual(response.status_code, 200)

    def test_privacy_policy_returns_200(self):
        response = self.client.get(reverse("core:privacy_policy"))
        self.assertEqual(response.status_code, 200)

    def test_terms_of_service_returns_200(self):
        response = self.client.get(reverse("core:terms_of_service"))
        self.assertEqual(response.status_code, 200)

    def test_help_center_returns_200(self):
        response = self.client.get(reverse("core:help_center"))
        self.assertEqual(response.status_code, 200)


class FooterLinkWiringTests(TestCase):
    """Every dead footer link named in the task is now a working <a href>."""

    def test_footer_links_resolve_and_render(self):
        response = self.client.get(reverse("core:home"))
        for url_name in [
            "career_advice", "resume_tips", "success_stories",
            "pricing", "employer_resources",
            "privacy_policy", "terms_of_service", "help_center",
        ]:
            self.assertContains(response, reverse(f"core:{url_name}"))
