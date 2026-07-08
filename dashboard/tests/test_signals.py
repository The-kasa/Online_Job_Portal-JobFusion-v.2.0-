"""
Tests for accounts/signals.py's M7 suspension-logging receiver
(on_user_suspension_state_changed).

Kept in dashboard/tests/ rather than accounts/tests/ to match this
milestone's file organization for M7-specific test additions (see
test_admin_services.py's module docstring for the same rationale) —
the receiver is exercised through the same admin-moderation surface
these other M7 tests cover.
"""

from django.test import TestCase

from accounts.services import reactivate_user, suspend_user
from applications.tests.factories import make_admin, make_seeker


class UserSuspensionSignalTests(TestCase):
    def test_signal_fires_on_suspend(self):
        """Fires signal:user.suspended when suspend_user is called."""
        admin = make_admin()
        seeker = make_seeker("signal_suspend")

        with self.assertLogs("accounts.signals", level="INFO") as cm:
            suspend_user(user=seeker, actor=admin, reason="signal test")

        self.assertTrue(any("signal:user.suspended" in message for message in cm.output))

    def test_signal_fires_on_reactivate(self):
        """Fires signal:user.reactivated when reactivate_user is called."""
        admin = make_admin()
        seeker = make_seeker("signal_reactivate")
        suspend_user(user=seeker, actor=admin, reason="signal test")

        with self.assertLogs("accounts.signals", level="INFO") as cm:
            reactivate_user(user=seeker, actor=admin)

        self.assertTrue(any("signal:user.reactivated" in message for message in cm.output))

    def test_signal_does_NOT_fire_on_unrelated_save(self):
        """
        Signal precision: saving User with only email changed does NOT
        fire the suspension signal. Firing when it shouldn't is as bad
        as not firing when it should.
        """
        seeker = make_seeker("signal_unrelated_save")

        with self.assertNoLogs("accounts.signals", level="INFO"):
            seeker.email = "changed@example.com"
            seeker.save(update_fields=["email"])

    def test_signal_does_NOT_fire_on_creation(self):
        """
        New users are never suspended at creation. The created=True
        early return prevents notification spam for account creation.
        """
        with self.assertNoLogs("accounts.signals", level="INFO"):
            make_seeker("signal_creation")

    def test_signal_does_NOT_fire_when_update_fields_omits_is_suspended(self):
        """
        Even if is_suspended happens to be True on the instance, a save
        with update_fields=['email'] must not fire the signal — the
        gate checks update_fields membership, not the current flag value.
        """
        admin = make_admin()
        seeker = make_seeker("signal_omitted_field")
        suspend_user(user=seeker, actor=admin, reason="setup")

        with self.assertNoLogs("accounts.signals", level="INFO"):
            seeker.email = "still-suspended@example.com"
            seeker.save(update_fields=["email"])

    def test_signal_log_captures_user_identity_but_not_actor(self):
        """
        Rule 8 discipline: the signal LOSES actor context by design.
        Its log record carries user_id/username but no actor_id or
        reason attribute — those live in the service's own log entry
        instead. Checked via the LogRecord's extra-set attributes, not
        the formatted message string (assertLogs's cm.output only
        contains the message text — extra={} fields are record
        attributes, not interpolated into the message).
        """
        admin = make_admin()
        seeker = make_seeker("signal_no_actor")

        with self.assertLogs("accounts.signals", level="INFO") as cm:
            suspend_user(user=seeker, actor=admin, reason="should not appear in signal log")

        signal_records = [r for r in cm.records if r.name == "accounts.signals"]
        self.assertTrue(signal_records)
        for record in signal_records:
            self.assertEqual(record.user_id, seeker.pk)
            self.assertEqual(record.username, seeker.username)
            self.assertFalse(hasattr(record, "actor_id"))
            self.assertFalse(hasattr(record, "reason"))
