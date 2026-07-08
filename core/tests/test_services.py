"""
Tests for core.services (log_activity + write_audit_log).

Covers:
- log_activity creates an ActivityLog row with correct fields
- log_activity handles nullable ip_address
- write_audit_log creates an AuditLog row with model_name/object_id
  extracted from the passed target instance
- write_audit_log handles nullable actor (system-initiated actions)
- write_audit_log preserves before/after state as JSONField dicts
"""

from django.test import TestCase

from applications.tests.factories import make_admin, make_pending_job, make_seeker
from core.models import ActivityLog, AuditLog
from core.services import log_activity, write_audit_log


class LogActivityServiceTests(TestCase):
    def setUp(self):
        self.user = make_seeker()

    def test_creates_activity_log_entry(self):
        """FR-073: log_activity writes an ActivityLog row."""
        entry = log_activity(
            user=self.user,
            action="user.login",
            description="Test description",
            ip_address="127.0.0.1",
        )

        self.assertIsInstance(entry, ActivityLog)
        self.assertEqual(entry.user, self.user)
        self.assertEqual(entry.action, "user.login")
        self.assertEqual(entry.description, "Test description")
        self.assertEqual(entry.ip_address, "127.0.0.1")

    def test_with_null_ip_address(self):
        """Rule 16: ip_address can be None (e.g., Client.login() in tests
        doesn't populate REMOTE_ADDR)."""
        entry = log_activity(user=self.user, action="user.login", ip_address=None)
        self.assertIsNone(entry.ip_address)

    def test_with_empty_description(self):
        """Empty description is valid — Rule 16 default state."""
        entry = log_activity(user=self.user, action="user.login", description="")
        self.assertEqual(entry.description, "")

    def test_keyword_only_args(self):
        """Service function signature is keyword-only (Phase 2 convention)."""
        with self.assertRaises(TypeError):
            log_activity(self.user, "user.login")


class WriteAuditLogServiceTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.target_job = make_pending_job()

    def test_creates_audit_log_entry(self):
        """FR-075: write_audit_log writes an AuditLog row."""
        entry = write_audit_log(
            actor=self.admin,
            action_type="approve",
            target=self.target_job,
            before_state={"status": "pending_approval"},
            after_state={"status": "published"},
        )

        self.assertIsInstance(entry, AuditLog)
        self.assertEqual(entry.actor, self.admin)
        self.assertEqual(entry.action_type, "approve")
        self.assertEqual(entry.model_name, "Job")
        self.assertEqual(entry.object_id, self.target_job.pk)

    def test_target_content_extracted_from_instance(self):
        """Design: target's model_name and object_id are extracted from the
        passed instance, not stored as a FK — docs/08 spec, no
        GenericForeignKey."""
        entry = write_audit_log(
            actor=self.admin,
            action_type="reject",
            target=self.target_job,
            before_state={},
            after_state={},
        )
        self.assertEqual(entry.model_name, self.target_job.__class__.__name__)
        self.assertEqual(entry.object_id, self.target_job.pk)

    def test_before_after_states_persist_as_dicts(self):
        """JSONField preserves dict structure — audit consumers can inspect
        arbitrary state shapes."""
        entry = write_audit_log(
            actor=self.admin,
            action_type="suspend",
            target=self.target_job,
            before_state={"status": "published", "suspension_reason": ""},
            after_state={"status": "suspended", "suspension_reason": "Policy violation"},
        )
        entry.refresh_from_db()
        self.assertEqual(entry.before_state["status"], "published")
        self.assertEqual(entry.after_state["suspension_reason"], "Policy violation")

    def test_actor_can_be_null_for_system_actions(self):
        """Rule 16: actor may be None for system-initiated actions (no such
        caller exists yet, but the schema allows it)."""
        entry = write_audit_log(
            actor=None,
            action_type="delete",
            target=self.target_job,
            before_state={},
            after_state={},
        )
        self.assertIsNone(entry.actor)

    def test_keyword_only_args(self):
        """Service function is keyword-only."""
        with self.assertRaises(TypeError):
            write_audit_log(self.admin, "approve", self.target_job, {}, {})
