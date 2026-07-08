"""
Rule 9 permission-gating tests for all 11 M7 admin URLs.

Pattern matches dashboard/tests/test_permissions.py: self.client.login(),
inline reverse() per test method, one class per URL. For the 8 GET-capable
views (4 ListViews, UserDetailView, 3 Category CRUD views) the standard
5-state check applies: seeker 403, employer 403, admin 200, superuser-
without-admin-role 403 (Rule 9 canonical), anonymous redirected to login.
For the 3 POST-only action views, GET is rejected via http_method_names
before role is even checked for an authenticated admin (405), while
non-admin/anonymous are still blocked by the permission mixins first (403 /
302) — a 4-state pattern instead of 5.
"""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from applications.tests.factories import (
    make_admin,
    make_employer,
    make_job_category,
    make_pending_employer,
    make_pending_job,
    make_seeker,
)


def make_plain_superuser(username="plain_superuser_perm"):
    """create_superuser does not set role — used for the Rule 9 canonical
    'is_superuser is not sufficient' check across every admin URL."""
    return User.objects.create_superuser(
        username=username, email=f"{username}@example.com", password="Pass1234!"
    )


class PendingEmployersPermissionTests(TestCase):
    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_pe_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_pe_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_pe_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        """Rule 9 canonical test."""
        superuser = make_plain_superuser("perm_pe_superuser")
        self.assertNotEqual(superuser.role, User.Role.ADMIN)
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class EmployerActionPermissionTests(TestCase):
    def setUp(self):
        self.target = make_pending_employer("perm_ea_target")

    def _url(self, action="approve"):
        return reverse(
            "dashboard:admin_employer_action",
            kwargs={"pk": self.target.employer_profile.pk, "action": action},
        )

    def test_get_returns_405_for_admin(self):
        admin = make_admin("perm_ea_admin_get")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 405)

    def test_post_valid_by_admin_redirects(self):
        admin = make_admin("perm_ea_admin_post")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(self._url("approve"))
        self.assertEqual(response.status_code, 302)

    def test_post_by_non_admin_gets_403(self):
        seeker = make_seeker("perm_ea_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(self._url("approve"))
        self.assertEqual(response.status_code, 403)

    def test_post_by_anonymous_redirects_to_login(self):
        response = self.client.post(self._url("approve"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class PendingJobsPermissionTests(TestCase):
    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_pj_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_pj_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_pj_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_pj_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class JobActionPermissionTests(TestCase):
    def setUp(self):
        employer = make_employer("perm_ja_employer")
        self.target = make_pending_job(employer=employer, title="Perm Job Action Target")

    def _url(self, action="approve"):
        return reverse(
            "dashboard:admin_job_action", kwargs={"slug": self.target.slug, "action": action}
        )

    def test_get_returns_405_for_admin(self):
        admin = make_admin("perm_ja_admin_get")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 405)

    def test_post_valid_by_admin_redirects(self):
        admin = make_admin("perm_ja_admin_post")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(self._url("approve"))
        self.assertEqual(response.status_code, 302)

    def test_post_by_non_admin_gets_403(self):
        seeker = make_seeker("perm_ja_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(self._url("approve"))
        self.assertEqual(response.status_code, 403)

    def test_post_by_anonymous_redirects_to_login(self):
        response = self.client.post(self._url("approve"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class UsersListPermissionTests(TestCase):
    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_ul_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_ul_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_ul_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_ul_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:admin_users"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class UserDetailPermissionTests(TestCase):
    def setUp(self):
        self.target = make_seeker("perm_ud_target")

    def _url(self):
        return reverse("dashboard:admin_user_detail", kwargs={"pk": self.target.pk})

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_ud_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_ud_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_ud_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_ud_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class UserActionPermissionTests(TestCase):
    def setUp(self):
        self.target = make_seeker("perm_ua_target")

    def _url(self, action="suspend"):
        return reverse(
            "dashboard:admin_user_action", kwargs={"pk": self.target.pk, "action": action}
        )

    def test_get_returns_405_for_admin(self):
        admin = make_admin("perm_ua_admin_get")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 405)

    def test_post_valid_by_admin_redirects(self):
        admin = make_admin("perm_ua_admin_post")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(self._url("suspend"), {"reason": "perm test suspend"})
        self.assertEqual(response.status_code, 302)

    def test_post_by_non_admin_gets_403(self):
        seeker = make_seeker("perm_ua_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.post(self._url("suspend"), {"reason": "perm test suspend"})
        self.assertEqual(response.status_code, 403)

    def test_post_by_anonymous_redirects_to_login(self):
        response = self.client.post(self._url("suspend"), {"reason": "perm test suspend"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class CategoryListPermissionTests(TestCase):
    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_cl_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_cl_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_cl_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_cl_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class CategoryCreatePermissionTests(TestCase):
    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_cc_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_category_create"))
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_cc_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_category_create"))
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_cc_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_category_create"))
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_cc_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_category_create"))
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:admin_category_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class CategoryUpdatePermissionTests(TestCase):
    def setUp(self):
        self.category = make_job_category("Perm Update Category")

    def _url(self):
        return reverse("dashboard:admin_category_edit", kwargs={"slug": self.category.slug})

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_cu_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_cu_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_cu_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_cu_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class CategoryDeletePermissionTests(TestCase):
    def setUp(self):
        self.category = make_job_category("Perm Delete Category")

    def _url(self):
        return reverse("dashboard:admin_category_delete", kwargs={"slug": self.category.slug})

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_cd_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_cd_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_cd_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_cd_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)


# ═══════════════════════════════════════════════════════════════
# M8a — Audit + Activity log viewer permission tests (FR-074, FR-076)
# ═══════════════════════════════════════════════════════════════


class AuditLogListPermissionTests(TestCase):
    def _url(self):
        return reverse("dashboard:admin_audit_log")

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_al_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_al_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_al_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_al_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class UserActivityLogPermissionTests(TestCase):
    def setUp(self):
        self.target = make_seeker("perm_ua_log_target")

    def _url(self):
        return reverse("dashboard:admin_user_activity", kwargs={"pk": self.target.pk})

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_ual_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_ual_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_ual_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_ual_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


# ═══════════════════════════════════════════════════════════════
# M8b-iii — Admin report permission tests (FR-058, FR-059)
# ═══════════════════════════════════════════════════════════════


class UserGrowthReportPermissionTests(TestCase):
    def _url(self):
        return reverse("dashboard:admin_report_user_growth")

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_ug_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_ug_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_ug_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_ug_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class JobPostingsReportPermissionTests(TestCase):
    def _url(self):
        return reverse("dashboard:admin_report_job_postings")

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_jp_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_jp_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_jp_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_jp_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class ApplicationVolumeReportPermissionTests(TestCase):
    def _url(self):
        return reverse("dashboard:admin_report_applications")

    def test_seeker_gets_403(self):
        seeker = make_seeker("perm_av_seeker")
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_employer_gets_403(self):
        employer = make_employer("perm_av_employer")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_admin_gets_200(self):
        admin = make_admin("perm_av_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 200)

    def test_superuser_without_admin_role_gets_403(self):
        superuser = make_plain_superuser("perm_av_superuser")
        self.client.login(username=superuser.username, password="Pass1234!")
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 403)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(self._url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
