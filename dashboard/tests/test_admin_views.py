"""
View integration + template rendering tests for M7 admin views.

Template-rendering assertions are consolidated here rather than a separate
test_admin_templates.py — no app in this codebase (jobs/, applications/,
accounts/, companies/) splits template assertions into their own file;
they always live alongside the view tests that trigger them.
"""

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from applications.tests.factories import (
    make_admin,
    make_employer,
    make_job,
    make_job_category,
    make_pending_employer,
    make_pending_job,
    make_seeker,
    make_suspended_user,
)
from core.models import AuditLog
from core.services import log_activity, write_audit_log
from jobs.models import Job, JobCategory
from notifications.services import notify


# ═══════════════════════════════════════════════════════════════
# Rule 6: assertNumQueries on the 4 M7 ListViews
# ═══════════════════════════════════════════════════════════════


class PendingEmployersQueryCountTests(TestCase):
    def test_query_count_bounded(self):
        """
        Rule 6 bound: 10 (was 9 pre-M8a).

        Breakdown: 1 session load + 1 auth user load + 2 admin_workload_context
        counts (pending employers, pending jobs — runs on every admin page) +
        1 notifications_context count_unread() (M8a Phase 3b — runs on every
        authenticated page render via the navbar) + 1 pagination count() +
        1 select_related list query (user, company) + 1 session-save
        SAVEPOINT/UPDATE/RELEASE trio (3 queries). Seeded 15 pending
        employers; the number that matters is that it stays constant as
        data grows, not the literal value.
        """
        admin = make_admin("qc_pe_admin")
        for i in range(15):
            make_employer(f"qc_pe_employer_{i}", with_approved_company=False)
        self.client.login(username=admin.username, password="Pass1234!")
        with self.assertNumQueries(10):
            response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertEqual(response.status_code, 200)


class PendingJobsQueryCountTests(TestCase):
    def test_query_count_bounded(self):
        """Rule 6 bound: 10 (was 9 pre-M8a). Same breakdown shape as
        PendingEmployers, plus the notifications_context count_unread()
        query (M8a Phase 3b)."""
        admin = make_admin("qc_pj_admin")
        employer = make_employer("qc_pj_employer")
        for i in range(15):
            make_pending_job(employer=employer, title=f"Pending Job {i}")
        self.client.login(username=admin.username, password="Pass1234!")
        with self.assertNumQueries(10):
            response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        self.assertEqual(response.status_code, 200)


class UsersListQueryCountTests(TestCase):
    def test_query_count_bounded_no_filters(self):
        """Rule 6 bound: 10 (was 9 pre-M8a — +1 for notifications_context's
        count_unread(), which runs on every authenticated page render via
        the navbar). admin_workload_context contributes the same 2 queries
        as before."""
        admin = make_admin("qc_ul_admin")
        for i in range(15):
            make_seeker(f"qc_ul_seeker_{i}")
        self.client.login(username=admin.username, password="Pass1234!")
        with self.assertNumQueries(10):
            response = self.client.get(reverse("dashboard:admin_users"))
        self.assertEqual(response.status_code, 200)

    def test_query_count_bounded_with_filters(self):
        """
        Rule 6 discipline: filters (?role=&suspended=&q=) must not add
        extra queries — they modify the same queryset's WHERE clause, not
        the query count.

        Bound: 10 (was 9 pre-M8a — +1 for notifications_context's
        count_unread()).
        """
        admin = make_admin("qc_ulf_admin")
        for i in range(15):
            make_seeker(f"qc_ulf_seeker_{i}")
        self.client.login(username=admin.username, password="Pass1234!")
        with self.assertNumQueries(10):
            response = self.client.get(
                reverse("dashboard:admin_users"), {"role": "job_seeker", "q": "qc_ulf"}
            )
        self.assertEqual(response.status_code, 200)


class CategoryListQueryCountTests(TestCase):
    def test_query_count_bounded(self):
        """Rule 6 bound: 10 (was 9 pre-M8a — +1 for notifications_context's
        count_unread()). annotate(job_count=Count('jobs')) folds the
        per-category job count into the single list query — no N+1."""
        admin = make_admin("qc_cl_admin")
        for i in range(15):
            make_job_category(f"QC Category {i}")
        self.client.login(username=admin.username, password="Pass1234!")
        with self.assertNumQueries(10):
            response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertEqual(response.status_code, 200)

    def test_category_list_ordered_after_annotate(self):
        """Rule 3 discipline: annotate(job_count) must chain explicit
        order_by. Verify the queryset's ordering is deterministic (by name)."""
        make_job_category("Zeta Category")
        make_job_category("Alpha Category")
        make_job_category("Mid Category")
        admin = make_admin("qc_cl_order_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        names = [c.name for c in response.context["categories"]]
        self.assertEqual(names, sorted(names))


# ═══════════════════════════════════════════════════════════════
# Rule 14: explicit-template resolution (first-time codification)
# ═══════════════════════════════════════════════════════════════


class Rule14TemplateResolutionTests(TestCase):
    """
    Each M7 view must resolve its own explicit template, not Django's
    implicit <app_label>/<model_name>_<suffix>.html fallback. Phase 4a's
    PendingJobsListView bug (silently rendering jobs/job_list.html before
    pending_jobs.html existed) is the exact scenario this guards against.
    """

    def test_pending_employers_resolves_explicit_template(self):
        admin = make_admin("r14_pe_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/pending_employers.html")

    def test_pending_jobs_resolves_explicit_template(self):
        admin = make_admin("r14_pj_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_jobs"))
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/pending_jobs.html")
        self.assertNotIn("jobs/job_list.html", template_names)

    def test_users_list_resolves_explicit_template(self):
        admin = make_admin("r14_ul_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"))
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/users_list.html")

    def test_user_detail_resolves_explicit_template(self):
        admin = make_admin("r14_ud_admin")
        target = make_seeker("r14_ud_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_user_detail", kwargs={"pk": target.pk})
        )
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/user_detail.html")

    def test_categories_list_resolves_explicit_template(self):
        admin = make_admin("r14_cl_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/categories_list.html")

    def test_category_create_resolves_explicit_template(self):
        admin = make_admin("r14_cc_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_category_create"))
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/category_form.html")

    def test_category_update_resolves_explicit_template(self):
        category = make_job_category("R14 Update Category")
        admin = make_admin("r14_cu_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_category_edit", kwargs={"slug": category.slug})
        )
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/category_form.html")

    def test_category_delete_resolves_explicit_template(self):
        category = make_job_category("R14 Delete Category")
        admin = make_admin("r14_cd_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_category_delete", kwargs={"slug": category.slug})
        )
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/category_delete_confirm.html")


# ═══════════════════════════════════════════════════════════════
# Rule 16: nullable-relationship rendering, populated + empty states
# (first-time codification — origin: Phase 5a's suspended_by crash)
# ═══════════════════════════════════════════════════════════════


class UserDetailViewRule16Tests(TestCase):
    def test_populated_state_renders_suspended_by_name(self):
        admin = make_admin("r16_populated_admin")
        target = make_suspended_user("r16_populated_target", actor=admin)
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_user_detail", kwargs={"pk": target.pk})
        )
        self.assertContains(response, admin.username)

    def test_empty_state_renders_placeholder_without_crash(self):
        """
        Phase 5a canonical bug: suspended_by=None while is_suspended=True is
        an atypical state (the service always sets suspended_by), but the
        template's {% if %} guard must handle it defensively without
        VariableDoesNotExist. This is the exact scenario Rule 16 was
        codified from.
        """
        admin = make_admin("r16_empty_admin")
        seeker = make_seeker("r16_empty_target")
        seeker.is_suspended = True
        seeker.is_active = False
        seeker.suspension_reason = "manually set for Rule 16 test"
        seeker.suspended_by = None
        seeker.save()
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_user_detail", kwargs={"pk": seeker.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "—")


# ═══════════════════════════════════════════════════════════════
# Rule 13: CategoryDeleteView + ProtectedError is correct enforcement
# ═══════════════════════════════════════════════════════════════


class CategoryDeleteViewProtectedErrorTests(TestCase):
    def test_delete_succeeds_when_no_jobs_use_category(self):
        category = make_job_category("Deletable Category")
        admin = make_admin("r13_ok_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_category_delete", kwargs={"slug": category.slug})
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(JobCategory.objects.filter(pk=category.pk).exists())

    def test_delete_fails_gracefully_when_jobs_use_category(self):
        category = make_job_category("Protected Category")
        employer = make_employer("r13_protected_employer")
        make_job(employer=employer, category=category, status=Job.Status.PUBLISHED)
        admin = make_admin("r13_protected_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_category_delete", kwargs={"slug": category.slug})
        )
        self.assertEqual(response.status_code, 302)
        messages_list = list(get_messages(response.wsgi_request))
        self.assertTrue(any("job" in m.message.lower() for m in messages_list))
        self.assertTrue(JobCategory.objects.filter(pk=category.pk).exists())


# ═══════════════════════════════════════════════════════════════
# Category CRUD happy paths
# ═══════════════════════════════════════════════════════════════


class CategoryCreateViewTests(TestCase):
    def test_post_valid_creates_category(self):
        admin = make_admin("cat_create_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_category_create"),
            {"name": "Brand New Category", "slug": "", "description": "A new category."},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(JobCategory.objects.filter(name="Brand New Category").exists())


class CategoryUpdateViewTests(TestCase):
    def test_post_valid_updates_category(self):
        category = make_job_category("Old Category Name")
        admin = make_admin("cat_update_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_category_edit", kwargs={"slug": category.slug}),
            {"name": "New Category Name", "slug": category.slug, "description": "Updated."},
        )
        self.assertEqual(response.status_code, 302)
        category.refresh_from_db()
        self.assertEqual(category.name, "New Category Name")


# ═══════════════════════════════════════════════════════════════
# UsersListView filter/search + pagination-preserves-filters
# ═══════════════════════════════════════════════════════════════


class UsersListViewFilterTests(TestCase):
    def test_role_filter(self):
        admin = make_admin("filter_role_admin")
        seeker = make_seeker("filter_role_seeker")
        make_employer("filter_role_employer")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"), {"role": "job_seeker"})
        usernames = [u.username for u in response.context["users"]]
        self.assertIn(seeker.username, usernames)
        self.assertNotIn("filter_role_employer", usernames)

    def test_suspension_state_filter(self):
        admin = make_admin("filter_susp_admin")
        suspended = make_suspended_user("filter_susp_target", actor=admin)
        active = make_seeker("filter_susp_active")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"), {"suspended": "1"})
        usernames = [u.username for u in response.context["users"]]
        self.assertIn(suspended.username, usernames)
        self.assertNotIn(active.username, usernames)

    def test_suspension_state_filter_active_only(self):
        admin = make_admin("filter_active_admin")
        suspended = make_suspended_user("filter_active_susp_target", actor=admin)
        active = make_seeker("filter_active_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"), {"suspended": "0"})
        usernames = [u.username for u in response.context["users"]]
        self.assertIn(active.username, usernames)
        self.assertNotIn(suspended.username, usernames)

    def test_search_query(self):
        admin = make_admin("filter_search_admin")
        seeker = make_seeker("uniquesearchtarget")
        make_seeker("filter_search_other")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"), {"q": "uniquesearch"})
        usernames = [u.username for u in response.context["users"]]
        self.assertEqual(usernames, [seeker.username])

    def test_invalid_role_ignored(self):
        """?role=malicious returns all users (not crash, not filter)."""
        admin = make_admin("filter_invalid_admin")
        make_seeker("filter_invalid_seeker")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"), {"role": "malicious"})
        self.assertEqual(response.status_code, 200)
        usernames = [u.username for u in response.context["users"]]
        self.assertIn("filter_invalid_seeker", usernames)
        self.assertIn(admin.username, usernames)

    def test_pagination_preserves_filters(self):
        admin = make_admin("filter_page_admin")
        for i in range(25):
            make_seeker(f"filter_page_seeker_{i}")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_users"), {"role": "job_seeker", "page": "2"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["current_role"], "job_seeker")
        self.assertContains(response, "role=job_seeker")


# ═══════════════════════════════════════════════════════════════
# Action view integration tests
# ═══════════════════════════════════════════════════════════════


class EmployerActionViewTests(TestCase):
    def test_approve_action_calls_service_and_redirects(self):
        admin = make_admin("action_ea_approve_admin")
        target = make_pending_employer("action_ea_approve_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse(
                "dashboard:admin_employer_action",
                kwargs={"pk": target.employer_profile.pk, "action": "approve"},
            )
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_employers"))
        target.employer_profile.refresh_from_db()
        self.assertTrue(target.employer_profile.is_approved)

    def test_reject_action_with_reason_calls_service(self):
        admin = make_admin("action_ea_reject_admin")
        target = make_pending_employer("action_ea_reject_target")
        target_pk = target.employer_profile.pk
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse(
                "dashboard:admin_employer_action",
                kwargs={"pk": target_pk, "action": "reject"},
            ),
            {"reason": "Not a good fit for the platform."},
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_employers"))
        from accounts.models import EmployerProfile

        self.assertFalse(EmployerProfile.objects.filter(pk=target_pk).exists())

    def test_reject_action_empty_reason_surfaces_form_error(self):
        admin = make_admin("action_ea_empty_admin")
        target = make_pending_employer("action_ea_empty_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse(
                "dashboard:admin_employer_action",
                kwargs={"pk": target.employer_profile.pk, "action": "reject"},
            ),
            {"reason": ""},
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_employers"))
        target.employer_profile.refresh_from_db()
        self.assertFalse(target.employer_profile.is_approved)

    def test_unknown_action_returns_404(self):
        admin = make_admin("action_ea_unknown_admin")
        target = make_pending_employer("action_ea_unknown_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse(
                "dashboard:admin_employer_action",
                kwargs={"pk": target.employer_profile.pk, "action": "warn"},
            )
        )
        self.assertEqual(response.status_code, 404)

    def test_get_returns_405(self):
        admin = make_admin("action_ea_get_admin")
        target = make_pending_employer("action_ea_get_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse(
                "dashboard:admin_employer_action",
                kwargs={"pk": target.employer_profile.pk, "action": "approve"},
            )
        )
        self.assertEqual(response.status_code, 405)

    def test_domain_error_surfaces_as_message(self):
        """Approving an already-approved employer raises
        EmployerAlreadyApprovedError, caught in form_valid()'s except
        AccountsDomainError branch and surfaced via messages.error()."""
        admin = make_admin("action_ea_domainerr_admin")
        target = make_employer("action_ea_domainerr_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse(
                "dashboard:admin_employer_action",
                kwargs={"pk": target.employer_profile.pk, "action": "approve"},
            )
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_employers"))
        messages_list = list(get_messages(response.wsgi_request))
        self.assertTrue(any("approved" in m.message.lower() for m in messages_list))


class JobActionViewTests(TestCase):
    def test_approve_action_calls_service_and_redirects(self):
        admin = make_admin("action_ja_approve_admin")
        employer = make_employer("action_ja_approve_employer")
        job = make_pending_job(employer=employer, title="Approve Action Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "approve"})
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_jobs"))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PUBLISHED)

    def test_reject_action_with_reason_calls_service(self):
        admin = make_admin("action_ja_reject_admin")
        employer = make_employer("action_ja_reject_employer")
        job = make_pending_job(employer=employer, title="Reject Action Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "reject"}),
            {"reason": "Incomplete job description."},
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_jobs"))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.REJECTED)

    def test_suspend_action_with_reason_calls_service(self):
        admin = make_admin("action_ja_suspend_admin")
        employer = make_employer("action_ja_suspend_employer")
        job = make_job(employer=employer, title="Suspend Action Job", status=Job.Status.PUBLISHED)
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "suspend"}),
            {"reason": "Reported as fraudulent."},
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_jobs"))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.SUSPENDED)

    def test_unknown_action_returns_404(self):
        admin = make_admin("action_ja_unknown_admin")
        employer = make_employer("action_ja_unknown_employer")
        job = make_pending_job(employer=employer, title="Unknown Action Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "warn"})
        )
        self.assertEqual(response.status_code, 404)

    def test_get_returns_405(self):
        admin = make_admin("action_ja_get_admin")
        employer = make_employer("action_ja_get_employer")
        job = make_pending_job(employer=employer, title="Get 405 Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "approve"})
        )
        self.assertEqual(response.status_code, 405)

    def test_domain_error_surfaces_as_message(self):
        """Approving an already-PUBLISHED job raises
        JobNotPendingApprovalError, caught in form_valid()'s except
        JobsDomainError branch and surfaced via messages.error()."""
        admin = make_admin("action_ja_domainerr_admin")
        employer = make_employer("action_ja_domainerr_employer")
        job = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Domain Err Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "approve"})
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_jobs"))
        messages_list = list(get_messages(response.wsgi_request))
        self.assertTrue(any("awaiting approval" in m.message.lower() for m in messages_list))

    def test_reject_action_empty_reason_surfaces_form_error(self):
        admin = make_admin("action_ja_empty_admin")
        employer = make_employer("action_ja_empty_employer")
        job = make_pending_job(employer=employer, title="Empty Reason Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_job_action", kwargs={"slug": job.slug, "action": "reject"}),
            {"reason": ""},
        )
        self.assertRedirects(response, reverse("dashboard:admin_pending_jobs"))
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PENDING_APPROVAL)


class UserActionViewTests(TestCase):
    def test_suspend_action_with_reason_calls_service(self):
        admin = make_admin("action_ua_suspend_admin")
        target = make_seeker("action_ua_suspend_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_user_action", kwargs={"pk": target.pk, "action": "suspend"}),
            {"reason": "Terms of service violation."},
        )
        self.assertRedirects(
            response, reverse("dashboard:admin_user_detail", kwargs={"pk": target.pk})
        )
        target.refresh_from_db()
        self.assertTrue(target.is_suspended)

    def test_reactivate_action_calls_service(self):
        admin = make_admin("action_ua_reactivate_admin")
        target = make_suspended_user("action_ua_reactivate_target", actor=admin)
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse(
                "dashboard:admin_user_action", kwargs={"pk": target.pk, "action": "reactivate"}
            )
        )
        self.assertRedirects(
            response, reverse("dashboard:admin_user_detail", kwargs={"pk": target.pk})
        )
        target.refresh_from_db()
        self.assertFalse(target.is_suspended)

    def test_unknown_action_returns_404(self):
        admin = make_admin("action_ua_unknown_admin")
        target = make_seeker("action_ua_unknown_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_user_action", kwargs={"pk": target.pk, "action": "warn"})
        )
        self.assertEqual(response.status_code, 404)

    def test_get_returns_405(self):
        admin = make_admin("action_ua_get_admin")
        target = make_seeker("action_ua_get_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(
            reverse("dashboard:admin_user_action", kwargs={"pk": target.pk, "action": "suspend"})
        )
        self.assertEqual(response.status_code, 405)

    def test_domain_error_surfaces_as_message(self):
        """Suspending an already-suspended user raises
        UserAlreadySuspendedError, caught in form_valid()'s except
        AccountsDomainError branch and surfaced via messages.error()."""
        admin = make_admin("action_ua_domainerr_admin")
        target = make_suspended_user("action_ua_domainerr_target", actor=admin)
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_user_action", kwargs={"pk": target.pk, "action": "suspend"}),
            {"reason": "second suspension attempt"},
        )
        self.assertRedirects(
            response, reverse("dashboard:admin_user_detail", kwargs={"pk": target.pk})
        )
        messages_list = list(get_messages(response.wsgi_request))
        self.assertTrue(any("already suspended" in m.message.lower() for m in messages_list))

    def test_suspend_action_empty_reason_surfaces_form_error(self):
        admin = make_admin("action_ua_empty_admin")
        target = make_seeker("action_ua_empty_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.post(
            reverse("dashboard:admin_user_action", kwargs={"pk": target.pk, "action": "suspend"}),
            {"reason": ""},
        )
        self.assertRedirects(
            response, reverse("dashboard:admin_user_detail", kwargs={"pk": target.pk})
        )
        target.refresh_from_db()
        self.assertFalse(target.is_suspended)


# ═══════════════════════════════════════════════════════════════
# Template rendering assertions
# (Rule 14 discipline + status badge integration)
# ═══════════════════════════════════════════════════════════════


class AdminTemplateRenderingTests(TestCase):
    def test_pending_employers_shows_empty_state(self):
        admin = make_admin("tmpl_pe_empty_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertContains(response, "No pending employer approvals")

    def test_pending_employers_shows_reject_form_in_collapse(self):
        admin = make_admin("tmpl_pe_reject_admin")
        make_pending_employer("tmpl_pe_reject_target")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_pending_employers"))
        self.assertContains(response, "collapse")
        self.assertContains(response, "Confirm rejection")

    def test_users_list_shows_suspended_badge(self):
        admin = make_admin("tmpl_ul_badge_admin")
        make_suspended_user("tmpl_ul_badge_target", actor=admin)
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_users"))
        self.assertContains(response, 'class="badge text-bg-danger"')
        self.assertContains(response, "Suspended")

    def test_categories_list_shows_job_count(self):
        admin = make_admin("tmpl_cl_count_admin")
        category = make_job_category("Job Count Category")
        employer = make_employer("tmpl_cl_count_employer")
        make_job(employer=employer, category=category, status=Job.Status.PUBLISHED)
        make_job(
            employer=employer, category=category, status=Job.Status.PUBLISHED, title="Second Job"
        )
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("dashboard:admin_categories"))
        self.assertContains(response, "2 jobs")

    def test_job_detail_admin_suspend_form_visible_for_admin_on_published_job(self):
        admin = make_admin("tmpl_jd_visible_admin")
        employer = make_employer("tmpl_jd_visible_employer")
        job = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Visible Suspend Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", kwargs={"slug": job.slug}))
        self.assertContains(response, "Suspend this job")

    def test_job_detail_admin_suspend_form_not_visible_on_draft_job(self):
        """
        A DRAFT job is only reachable by its owner or is_staff (Django's
        built-in flag, distinct from role='admin'). An admin without
        is_staff hitting a draft job's URL gets 404 — the suspend form
        never has a chance to render because the page itself 404s.
        """
        admin = make_admin("tmpl_jd_draft_admin")
        employer = make_employer("tmpl_jd_draft_employer")
        job = make_job(employer=employer, status=Job.Status.DRAFT, title="Draft Suspend Job")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", kwargs={"slug": job.slug}))
        self.assertEqual(response.status_code, 404)

    def test_job_detail_admin_suspend_form_not_visible_for_non_admin(self):
        seeker = make_seeker("tmpl_jd_nonadmin_seeker")
        employer = make_employer("tmpl_jd_nonadmin_employer")
        job = make_job(
            employer=employer, status=Job.Status.PUBLISHED, title="Non Admin Suspend Job"
        )
        self.client.login(username=seeker.username, password="Pass1234!")
        response = self.client.get(reverse("jobs:detail", kwargs={"slug": job.slug}))
        self.assertNotContains(response, "Suspend this job")

    def test_job_detail_admin_suspend_form_not_visible_for_anonymous(self):
        employer = make_employer("tmpl_jd_anon_employer")
        job = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Anon Suspend Job")
        response = self.client.get(reverse("jobs:detail", kwargs={"slug": job.slug}))
        self.assertNotContains(response, "Suspend this job")


# ═══════════════════════════════════════════════════════════════
# M8a — Audit + Activity log viewer integration tests (FR-074, FR-076)
# ═══════════════════════════════════════════════════════════════


class AuditLogListViewIntegrationTests(TestCase):
    def setUp(self):
        self.admin = make_admin("al_int_admin")
        self.client.login(username=self.admin.username, password="Pass1234!")
        self.url = reverse("dashboard:admin_audit_log")

    def test_rule_14_explicit_template_resolves(self):
        """Rule 14: audit_log.html resolves, no fallback."""
        response = self.client.get(self.url)
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/audit_log.html")
        self.assertNotIn("core/auditlog_list.html", template_names)

    def test_action_type_filter_valid_value(self):
        """Valid filter value narrows results correctly."""
        job = make_pending_job()
        write_audit_log(
            actor=self.admin, action_type="approve", target=job,
            before_state={}, after_state={},
        )
        write_audit_log(
            actor=self.admin, action_type="reject", target=job,
            before_state={}, after_state={},
        )

        response = self.client.get(self.url, {"action_type": "approve"})
        actions = [e.action_type for e in response.context["audit_entries"]]
        self.assertIn("approve", actions)
        self.assertNotIn("reject", actions)

    def test_date_from_filter_excludes_earlier_entries(self):
        """?date_from= restricts to entries at or after that date."""
        from datetime import timedelta

        from django.utils import timezone

        job = make_pending_job()
        old_entry = write_audit_log(
            actor=self.admin, action_type="approve", target=job,
            before_state={}, after_state={},
        )
        AuditLog.objects.filter(pk=old_entry.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )
        recent_entry = write_audit_log(
            actor=self.admin, action_type="reject", target=job,
            before_state={}, after_state={},
        )

        date_from = timezone.localdate() - timedelta(days=1)
        response = self.client.get(self.url, {"date_from": date_from.isoformat()})
        entries = response.context["audit_entries"]
        pks = [e.pk for e in entries]
        self.assertIn(recent_entry.pk, pks)
        self.assertNotIn(old_entry.pk, pks)

    def test_date_to_filter_excludes_later_entries(self):
        """?date_to= restricts to entries at or before that date."""
        from datetime import timedelta

        from django.utils import timezone

        job = make_pending_job()
        old_entry = write_audit_log(
            actor=self.admin, action_type="approve", target=job,
            before_state={}, after_state={},
        )
        AuditLog.objects.filter(pk=old_entry.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )
        recent_entry = write_audit_log(
            actor=self.admin, action_type="reject", target=job,
            before_state={}, after_state={},
        )

        date_to = timezone.localdate() - timedelta(days=1)
        response = self.client.get(self.url, {"date_to": date_to.isoformat()})
        entries = response.context["audit_entries"]
        pks = [e.pk for e in entries]
        self.assertIn(old_entry.pk, pks)
        self.assertNotIn(recent_entry.pk, pks)

    def test_date_filter_invalid_format_ignored(self):
        """Rule 16/9 spirit: an unparseable date string yields "no filter
        applied," not a crash (_parse_date returns None on ValueError)."""
        job = make_pending_job()
        write_audit_log(
            actor=self.admin, action_type="approve", target=job,
            before_state={}, after_state={},
        )
        response = self.client.get(self.url, {"date_from": "not-a-date"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["audit_entries"]), 1)

    def test_action_type_filter_invalid_value_ignored(self):
        """Rule 9 spirit at query level: invalid action_type is silently
        ignored, no error, no filter applied."""
        job = make_pending_job()
        write_audit_log(
            actor=self.admin, action_type="approve", target=job,
            before_state={}, after_state={},
        )

        response = self.client.get(self.url, {"action_type": "malicious'--drop--"})
        self.assertEqual(response.status_code, 200)
        entries = response.context["audit_entries"]
        self.assertEqual(len(entries), 1)

    def test_actor_filter_by_valid_pk(self):
        job = make_pending_job()
        other_admin = make_admin("al_int_other_admin")
        write_audit_log(
            actor=self.admin, action_type="approve", target=job,
            before_state={}, after_state={},
        )
        write_audit_log(
            actor=other_admin, action_type="reject", target=job,
            before_state={}, after_state={},
        )

        response = self.client.get(self.url, {"actor": self.admin.pk})
        entries = response.context["audit_entries"]
        actor_pks = [e.actor.pk for e in entries]
        self.assertEqual(set(actor_pks), {self.admin.pk})

    def test_empty_state_renders_when_no_entries(self):
        """Rule 16: empty state renders when no audit entries exist."""
        response = self.client.get(self.url)
        self.assertContains(response, "No audit entries match your filters")

    def test_query_count_bounded(self):
        """
        Rule 6: AuditLogListView query count with 15 seeded entries.

        Bound: 11
        Breakdown: 1 session load + 1 auth user load + 1 pagination
        COUNT(*) on AuditLog + 1 notifications_context count_unread +
        2 admin_workload_context counts (pending employers, pending
        jobs) + 1 admin_list query for the actor filter dropdown +
        1 paginated slice SELECT with select_related('actor') + 3 for
        the test client's session-save SAVEPOINT/UPDATE/RELEASE trio.
        """
        job = make_pending_job()
        for _ in range(15):
            write_audit_log(
                actor=self.admin, action_type="approve", target=job,
                before_state={}, after_state={},
            )

        with self.assertNumQueries(11):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)


class UserActivityLogViewPermissionEdgeTests(TestCase):
    """DetailView edge case not covered by the 5-state permission matrix."""

    def test_bad_pk_returns_404(self):
        admin = make_admin("ual_edge_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        bad_url = reverse("dashboard:admin_user_activity", kwargs={"pk": 999_999})
        response = self.client.get(bad_url)
        self.assertEqual(response.status_code, 404)


class UserActivityLogViewIntegrationTests(TestCase):
    def setUp(self):
        self.admin = make_admin("ual_int_admin")
        self.target = make_seeker("ual_int_target")
        self.client.login(username=self.admin.username, password="Pass1234!")
        self.url = reverse("dashboard:admin_user_activity", kwargs={"pk": self.target.pk})

    def test_rule_14_explicit_template_resolves(self):
        response = self.client.get(self.url)
        template_names = [t.name for t in response.templates if t.name]
        self.assertEqual(template_names[0], "dashboard/admin/user_activity_log.html")

    def test_target_user_activity_rendered(self):
        log_activity(
            user=self.target, action="user.login",
            description="Login test", ip_address="127.0.0.1",
        )
        log_activity(
            user=self.target, action="profile.updated",
            description="", ip_address=None,
        )

        response = self.client.get(self.url)
        self.assertContains(response, "Login test")
        # Rule 16: entry with null ip_address renders as a placeholder
        self.assertContains(response, "—")

    def test_empty_state_renders_when_no_activity(self):
        """Rule 16: no activity yet — empty state message."""
        response = self.client.get(self.url)
        self.assertContains(response, "No activity recorded for this user yet")

    def test_target_unread_count_in_context(self):
        """FR-074 usability: target's unread notification count is shown
        for admin observability."""
        notify(user=self.target, type="application.received", message="Test")
        response = self.client.get(self.url)
        self.assertEqual(response.context["target_unread_notifications"], 1)
