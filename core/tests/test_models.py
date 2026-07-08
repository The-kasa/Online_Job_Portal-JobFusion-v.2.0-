"""
Tests for core.models.

Preserves M4-era SkillModelTests verbatim. Adds M8a's ActivityLog and
AuditLog model tests.
"""

from django.test import TestCase

from applications.tests.factories import make_admin, make_pending_job, make_seeker
from core.models import ActivityLog, AuditLog, Skill


class SkillModelTests(TestCase):
    def test_slug_auto_generated_from_name(self):
        skill = Skill.objects.create(name="Python Programming")
        self.assertEqual(skill.slug, "python-programming")

    def test_explicit_slug_is_preserved(self):
        skill = Skill.objects.create(name="C++", slug="cpp")
        self.assertEqual(skill.slug, "cpp")

    def test_str_returns_name(self):
        """Rule 13 gap closure: Skill.__str__() (pre-existing gap since M4)."""
        skill = Skill.objects.create(name="Django")
        self.assertEqual(str(skill), "Django")


class ActivityLogModelTests(TestCase):
    def setUp(self):
        self.user = make_seeker()

    def test_create_and_str(self):
        """__str__ format includes username, action display, and timestamp."""
        entry = ActivityLog.objects.create(
            user=self.user,
            action="user.login",
            description="Test",
            ip_address="127.0.0.1",
        )
        s = str(entry)
        self.assertIn(self.user.username, s)
        self.assertIn("Logged In", s)

    def test_default_description_is_empty(self):
        """Rule 16: description is blank-allowed by default. Templates
        guard this via {% if entry.description %}."""
        entry = ActivityLog.objects.create(user=self.user, action="user.login")
        self.assertEqual(entry.description, "")

    def test_default_ip_address_is_none(self):
        """Rule 16: ip_address is null-allowed. Templates guard this via
        {% if entry.ip_address %}."""
        entry = ActivityLog.objects.create(user=self.user, action="user.login")
        self.assertIsNone(entry.ip_address)

    def test_ordering_by_created_at_descending(self):
        """Newest first — activity log is chronological."""
        e1 = ActivityLog.objects.create(user=self.user, action="user.login")
        e2 = ActivityLog.objects.create(user=self.user, action="profile.updated")
        entries = list(ActivityLog.objects.filter(user=self.user))
        self.assertEqual(entries[0].pk, e2.pk)
        self.assertEqual(entries[1].pk, e1.pk)


class AuditLogModelTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.target_job = make_pending_job()

    def test_create_with_full_context(self):
        """FR-075: audit entry with actor, action_type, target, states."""
        entry = AuditLog.objects.create(
            actor=self.admin,
            action_type="approve",
            model_name="Job",
            object_id=self.target_job.pk,
            before_state={"status": "pending_approval"},
            after_state={"status": "published"},
        )
        self.assertEqual(entry.actor, self.admin)
        self.assertEqual(entry.action_type, "approve")
        self.assertEqual(entry.model_name, "Job")
        self.assertEqual(entry.object_id, self.target_job.pk)
        self.assertEqual(entry.before_state, {"status": "pending_approval"})
        self.assertEqual(entry.after_state, {"status": "published"})

    def test_actor_can_be_null(self):
        """Rule 16 + docs/08 Relationship Rationale: actor is SET_NULL on
        delete. Audit records must outlive their actors."""
        entry = AuditLog.objects.create(
            actor=None,
            action_type="delete",
            model_name="JobCategory",
            object_id=99,
            before_state={"name": "DeletedCategory"},
            after_state={"deleted": True},
        )
        self.assertIsNone(entry.actor)

    def test_actor_set_null_on_admin_delete(self):
        """Rule 16 + SET_NULL cascade: when the actor admin is deleted, the
        audit entry survives with actor=None — accountability preserved."""
        entry = AuditLog.objects.create(
            actor=self.admin,
            action_type="approve",
            model_name="Job",
            object_id=self.target_job.pk,
            before_state={},
            after_state={},
        )

        self.admin.delete()

        entry.refresh_from_db()
        self.assertIsNone(entry.actor)

    def test_str_representation_with_actor(self):
        entry = AuditLog.objects.create(
            actor=self.admin,
            action_type="approve",
            model_name="Job",
            object_id=self.target_job.pk,
            before_state={},
            after_state={},
        )
        s = str(entry)
        self.assertIn(self.admin.username, s)
        self.assertIn("Job", s)

    def test_str_representation_with_null_actor(self):
        """Rule 16: __str__ handles None actor gracefully — renders
        "[deleted admin]" instead of crashing on None.username."""
        entry = AuditLog.objects.create(
            actor=None,
            action_type="delete",
            model_name="JobCategory",
            object_id=99,
            before_state={},
            after_state={},
        )
        s = str(entry)
        self.assertIn("[deleted admin]", s)

    def test_default_before_after_are_empty_dicts(self):
        """Default JSONField values are empty dicts, not None. Templates
        guard this via {% if entry.before_state %}."""
        entry = AuditLog.objects.create(
            actor=self.admin,
            action_type="approve",
            model_name="Job",
            object_id=self.target_job.pk,
        )
        self.assertEqual(entry.before_state, {})
        self.assertEqual(entry.after_state, {})

    def test_ordering_by_created_at_descending(self):
        e1 = AuditLog.objects.create(
            actor=self.admin,
            action_type="approve",
            model_name="Job",
            object_id=1,
        )
        e2 = AuditLog.objects.create(
            actor=self.admin,
            action_type="reject",
            model_name="Job",
            object_id=2,
        )
        entries = list(AuditLog.objects.all())
        self.assertEqual(entries[0].pk, e2.pk)
        self.assertEqual(entries[1].pk, e1.pk)
