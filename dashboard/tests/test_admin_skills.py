"""M10 Phase 2 — Skills management admin views."""

from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import make_admin, make_employer, make_job, make_job_category, make_seeker
from core.models import AuditLog, Skill


class SkillListPermissionTests(TestCase):
    def test_admin_gets_200(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_skills"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        from accounts.models import User

        superuser = User.objects.create_superuser(
            username="plain_superuser_sk", email="pssk@example.com", password="Pass1234!"
        )
        self.assertNotEqual(superuser.role, User.Role.ADMIN)
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_skills"))
        self.assertEqual(response.status_code, 403)

    def test_seeker_gets_403(self):
        seeker = make_seeker()
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_skills"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer()
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_skills"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected(self):
        response = self.client.get(reverse("dashboard:admin_skills"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class SkillListViewTests(TestCase):
    def test_orders_by_job_count_desc(self):
        admin = make_admin()
        employer = make_employer("skill_emp")
        category = make_job_category()
        popular = Skill.objects.create(name="Popular Skill")
        rare = Skill.objects.create(name="Rare Skill")
        job = make_job(employer=employer, category=category)
        job.required_skills.add(popular)

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_skills"))
        skills = list(response.context["skills"])
        self.assertEqual(skills[0], popular)
        self.assertIn(rare, skills)


class SkillCreateViewTests(TestCase):
    def test_create_skill(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(reverse("dashboard:admin_skill_create"), {"name": "Kubernetes"})
        self.assertRedirects(response, reverse("dashboard:admin_skills"))
        self.assertTrue(Skill.objects.filter(name="Kubernetes").exists())

    def test_blank_name_rejected(self):
        admin = make_admin()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(reverse("dashboard:admin_skill_create"), {"name": "   "})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Skill.objects.filter(name="   ").exists())


class SkillUpdateViewTests(TestCase):
    def test_update_skill_name(self):
        admin = make_admin()
        skill = Skill.objects.create(name="Old Name")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_skill_edit", kwargs={"slug": skill.slug}), {"name": "New Name"}
        )
        self.assertRedirects(response, reverse("dashboard:admin_skills"))
        skill.refresh_from_db()
        self.assertEqual(skill.name, "New Name")


class SkillDeleteViewTests(TestCase):
    def test_delete_unused_skill(self):
        admin = make_admin()
        skill = Skill.objects.create(name="Unused Skill")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(reverse("dashboard:admin_skill_delete", kwargs={"slug": skill.slug}))
        self.assertRedirects(response, reverse("dashboard:admin_skills"))
        self.assertFalse(Skill.objects.filter(pk=skill.pk).exists())
        self.assertTrue(AuditLog.objects.filter(action_type="delete", model_name="Skill").exists())

    def test_delete_used_skill_removes_m2m_not_protected(self):
        """
        Job.required_skills is a plain ManyToManyField (no on_delete=PROTECT
        possible on M2M) — deleting a used skill succeeds and just drops the
        join row, verified directly rather than assumed.
        """
        admin = make_admin()
        employer = make_employer("skill_del_emp")
        category = make_job_category()
        skill = Skill.objects.create(name="Used Skill")
        job = make_job(employer=employer, category=category)
        job.required_skills.add(skill)

        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(reverse("dashboard:admin_skill_delete", kwargs={"slug": skill.slug}))
        self.assertRedirects(response, reverse("dashboard:admin_skills"))
        self.assertFalse(Skill.objects.filter(pk=skill.pk).exists())
        self.assertEqual(job.required_skills.count(), 0)
