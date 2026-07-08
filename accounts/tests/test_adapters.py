from unittest.mock import MagicMock

from django.test import TestCase

from accounts.adapters import SocialAccountAdapter
from accounts.models import User


class SocialAccountAdapterTests(TestCase):
    def test_populate_user_defaults_to_job_seeker(self):
        """
        M10: SOCIALACCOUNT_AUTO_SIGNUP has no role-choice step, so a fresh
        social signup (role="" — User.role has no model default) must be
        defaulted to job_seeker here, or accounts.signals.create_role_profile
        won't create a JobSeekerProfile/EmployerProfile and
        DashboardRedirectView bounces the user back to login forever.
        """
        adapter = SocialAccountAdapter()
        sociallogin = MagicMock()
        sociallogin.user = User(username="", email="", role="")

        result = adapter.populate_user(
            request=None,
            sociallogin=sociallogin,
            data={"email": "social@example.com", "username": "socialuser", "name": "Social User"},
        )

        self.assertEqual(result.role, User.Role.JOB_SEEKER)
        self.assertEqual(result.username, "socialuser")
        self.assertEqual(result.email, "social@example.com")

    def test_populate_user_does_not_override_existing_role(self):
        """Defensive: if a role somehow arrives already set, don't clobber it."""
        adapter = SocialAccountAdapter()
        sociallogin = MagicMock()
        sociallogin.user = User(username="", email="", role=User.Role.EMPLOYER)

        result = adapter.populate_user(
            request=None,
            sociallogin=sociallogin,
            data={"email": "social@example.com", "username": "socialuser"},
        )

        self.assertEqual(result.role, User.Role.EMPLOYER)
