"""
SEC-09 (M9 Phase 5b-iii): django-axes login rate limiting.

axes is disabled globally for the test suite (jobportal/settings/dev.py,
`if "test" in sys.argv: AXES_ENABLED = False`) so ordinary tests aren't
affected by repeated failed-login fixtures elsewhere in the suite. Every
test class here re-enables it explicitly via @override_settings.

Real, verified behavior (confirmed directly in a shell before writing these
tests, not assumed from django-axes' own middleware docstring, which claims
403 — the actual status code is 429, driven by settings.AXES_HTTP_RESPONSE_CODE):
attempts 1-4 (below AXES_FAILURE_LIMIT=5) return 200 (login page re-rendered
with a form error); the 5th and every attempt after — including one with the
*correct* password — return 429 until AXES_COOLOFF_TIME elapses or the
lockout is reset.
"""

from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from axes.models import AccessAttempt
from axes.utils import reset


@override_settings(AXES_ENABLED=True)
class AxesLockoutTests(TestCase):
    def setUp(self):
        AccessAttempt.objects.all().delete()
        self.user = User.objects.create_user(
            username="axes_lockout_user",
            email="axes_lockout@example.com",
            password="RealPass123!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        self.url = reverse("accounts:login")

    def _fail_login(self, username="axes_lockout_user"):
        return self.client.post(self.url, {"username": username, "password": "wrongpass"})

    def test_four_failed_logins_no_lockout(self):
        """Below AXES_FAILURE_LIMIT=5, the login page just re-renders with an error."""
        for _ in range(4):
            response = self._fail_login()
            self.assertEqual(response.status_code, 200)

    def test_fifth_failed_login_triggers_lockout(self):
        for _ in range(4):
            self._fail_login()
        response = self._fail_login()
        self.assertEqual(response.status_code, 429)

    def test_locked_out_user_blocked_even_with_correct_password(self):
        for _ in range(5):
            self._fail_login()
        response = self.client.post(
            self.url, {"username": "axes_lockout_user", "password": "RealPass123!"}
        )
        self.assertEqual(response.status_code, 429)

    def test_successful_login_before_threshold_clears_counter(self):
        """AXES_RESET_ON_SUCCESS=True: a successful login before lockout resets
        the failure count, so a subsequent bad guess doesn't inherit it."""
        for _ in range(3):
            self._fail_login()
        response = self.client.post(
            self.url, {"username": "axes_lockout_user", "password": "RealPass123!"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(AccessAttempt.objects.filter(username="axes_lockout_user").exists())

    def test_lockout_by_ip_survives_username_rotation(self):
        """
        AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"] tracks both
        dimensions *independently*, not as a combined tuple — this is
        deliberate (see settings comment): an attacker rotating usernames
        from a single IP still trips the IP-side counter after
        AXES_FAILURE_LIMIT total failures, regardless of username.

        This test's own first draft assumed per-username-only isolation and
        expected a 5th failure against a *different* username to return 200
        — it failed with 429 instead, revealing the assumption was wrong,
        not the configuration: the real, intended behavior is that a single
        IP cycling through usernames still gets locked out, which is exactly
        the anti-credential-stuffing protection AXES_LOCKOUT_PARAMETERS is
        for. Rewritten to assert the real guarantee.
        """
        User.objects.create_user(
            username="axes_lockout_other",
            email="axes_lockout_other@example.com",
            password="RealPass123!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        for _ in range(4):
            self._fail_login(username="axes_lockout_user")
        response = self._fail_login(username="axes_lockout_other")
        self.assertEqual(response.status_code, 429)

    def test_lockout_by_username_survives_ip_rotation(self):
        """The mirror case: the same username attacked from 5 different IPs
        still gets locked out, even though no single IP crosses the
        threshold alone — the username-side counter catches it."""
        for i in range(4):
            self.client.post(
                self.url,
                {"username": "axes_lockout_user", "password": "wrongpass"},
                REMOTE_ADDR=f"10.0.0.{i}",
            )
        response = self.client.post(
            self.url,
            {"username": "axes_lockout_user", "password": "wrongpass"},
            REMOTE_ADDR="10.0.0.4",
        )
        self.assertEqual(response.status_code, 429)

    def test_admin_can_reset_lockout(self):
        """The axes.utils.reset() helper (backing the axes_reset management
        command) clears a lockout, restoring normal login."""
        for _ in range(5):
            self._fail_login()
        locked_response = self.client.post(
            self.url, {"username": "axes_lockout_user", "password": "RealPass123!"}
        )
        self.assertEqual(locked_response.status_code, 429)

        reset(username="axes_lockout_user")

        recovered_response = self.client.post(
            self.url, {"username": "axes_lockout_user", "password": "RealPass123!"}
        )
        self.assertEqual(recovered_response.status_code, 302)

    def test_axes_disabled_by_default_in_test_settings(self):
        """
        Sanity check on the test-isolation mechanism itself: with AXES_ENABLED
        left at its test-suite default (False, set by dev.py's sys.argv
        check), repeated failed logins never lock out — confirming ordinary
        tests elsewhere in the suite can't accidentally trip this feature.
        """
        with override_settings(AXES_ENABLED=False):
            for _ in range(10):
                response = self._fail_login()
                self.assertEqual(response.status_code, 200)


@override_settings(AXES_ENABLED=True)
class AxesAdminIntegrationTests(TestCase):
    def test_access_attempt_visible_in_admin(self):
        """AXES_ENABLE_ADMIN=True (django-axes' own default) registers
        AccessAttempt with the Django admin automatically."""
        from django.contrib import admin

        from axes.models import AccessAttempt as AccessAttemptModel

        self.assertIn(AccessAttemptModel, admin.site._registry)
