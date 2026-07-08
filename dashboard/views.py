"""
Dashboard views.

Thin — all data assembly delegated to dashboard.services. Views only:
1. Enforce role via mixins (RBAC at view level, NFR-SEC-05)
2. Pull stats via services
3. Pass to template

No ORM queries live in views. No business logic. No inline stat calculation.
"""

import csv
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
)

from accounts.exceptions import AccountsDomainError
from accounts.models import EmployerProfile, User
from accounts.services import approve_employer, reactivate_user, reject_employer, suspend_user
from companies.forms import CompanyForm
from companies.models import Company
from core.models import ActivityLog, AuditLog, Skill, SiteSettings
from core.services import write_audit_log
from dashboard.forms import (
    AnnouncementForm,
    ApproveEmployerForm,
    ApproveJobForm,
    JobCategoryForm,
    ReactivateUserForm,
    RejectEmployerForm,
    RejectJobForm,
    SiteSettingsForm,
    SkillForm,
    SuspendJobForm,
    SuspendUserForm,
)
from dashboard.permissions import AdminRequiredMixin, EmployerRequiredMixin, JobSeekerRequiredMixin
from notifications.services import notify
from dashboard.services import (
    get_admin_stats,
    get_application_volume_report,
    get_employer_stats,
    get_job_postings_report,
    get_job_seeker_stats,
    get_user_growth_report,
)
from jobs.exceptions import JobsDomainError
from jobs.models import Job, JobCategory
from jobs.services import approve_job, reject_job, suspend_job


def _parse_date(value, default=None):
    """
    Parse a YYYY-MM-DD string into a date. Returns `default` on any
    parse failure — invalid input yields "no filter applied" (or a
    caller-supplied fallback), not a crash.

    Module-level helper (Rule 8 seam, M8b-iii Phase 2): extracted from
    AuditLogListView, which was its sole owner through M8a. M8b-iii's
    3 report views need identical date-range parsing, so this moved
    from a private instance method to a shared function rather than
    duplicating the try/except 3 more times. AuditLogListView's own
    calls pass no `default`, so its behavior is unchanged (None on
    empty/invalid, exactly as before) — the `default` parameter is an
    additive extension for M8b-iii's "fall back to last 30 days" need,
    not a behavior change to the M8a call sites.
    """
    if not value:
        return default
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return default


class DashboardRedirectView(LoginRequiredMixin, View):
    """
    Central dispatcher at /dashboard/.

    Routes authenticated users to their role-specific dashboard.
    Unapproved employers are routed to the pending-approval landing page
    (they must not see the empty employer dashboard).

    LoginRequiredMixin handles the unauthenticated case (redirect to login
    with ?next= preserved).
    """

    def get(self, request, *args, **kwargs):
        user = request.user
        role = getattr(user, "role", None)

        if role == User.Role.JOB_SEEKER:
            return redirect("dashboard:job_seeker")

        if role == User.Role.EMPLOYER:
            employer_profile = getattr(user, "employer_profile", None)
            if employer_profile is None or not employer_profile.is_approved:
                return redirect("dashboard:employer_pending")
            return redirect("dashboard:employer")

        if role == User.Role.ADMIN:
            return redirect("dashboard:admin_home")

        # Defensive fallback for a user with no recognized role. In practice
        # this should never fire given accounts/models.User's required role
        # field, but returning to login is the safe recovery path if it does.
        return redirect("accounts:login")


class JobSeekerDashboardView(LoginRequiredMixin, JobSeekerRequiredMixin, TemplateView):
    """FR-049."""

    template_name = "dashboard/job_seeker_dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["stats"] = get_job_seeker_stats(job_seeker_profile=self.request.user.job_seeker_profile)
        return ctx


class EmployerDashboardView(LoginRequiredMixin, EmployerRequiredMixin, TemplateView):
    """
    FR-048.

    Approved employers only — unapproved employers are caught by the
    dispatcher and redirected to EmployerPendingApprovalView. If somehow an
    unapproved employer reaches this URL directly, get() below performs a
    second check and re-routes.
    """

    template_name = "dashboard/employer_dashboard.html"

    def get(self, request, *args, **kwargs):
        # Second-layer guard for direct URL access. Defense in depth — the
        # dispatcher already routes unapproved employers away, but
        # bookmarks/history can bypass the dispatcher.
        employer_profile = request.user.employer_profile
        if not employer_profile.is_approved:
            return redirect("dashboard:employer_pending")
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["stats"] = get_employer_stats(employer_profile=self.request.user.employer_profile)
        return ctx


class EmployerPendingApprovalView(LoginRequiredMixin, EmployerRequiredMixin, TemplateView):
    """
    Landing page for employers whose accounts are pending admin approval.

    FR-019 gates: employer profile requires admin approval before posting
    jobs. This view exists so unapproved employers don't see a broken empty
    dashboard.
    """

    template_name = "dashboard/employer_pending.html"


class AdminDashboardView(LoginRequiredMixin, AdminRequiredMixin, TemplateView):
    """FR-050."""

    template_name = "dashboard/admin_dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["stats"] = get_admin_stats()
        # M10 Phase 2: Companies/Skills/Announcements/Site Settings now
        # have real views — placeholders from Phase 1 replaced.
        ctx["management_items"] = [
            {"label": "Users", "url": reverse("dashboard:admin_users"), "icon": "people"},
            {"label": "Companies", "url": reverse("dashboard:admin_companies"), "icon": "building"},
            {"label": "Jobs", "url": reverse("dashboard:admin_pending_jobs"), "icon": "briefcase"},
            {"label": "Skills", "url": reverse("dashboard:admin_skills"), "icon": "lightning-charge"},
            {"label": "Categories", "url": reverse("dashboard:admin_categories"), "icon": "tags"},
            {"label": "Announcements", "url": reverse("dashboard:admin_announcements"), "icon": "megaphone"},
            {"label": "Site Settings", "url": reverse("dashboard:admin_site_settings"), "icon": "sliders"},
            {"label": "Audit Log", "url": reverse("dashboard:admin_audit_log"), "icon": "clock-history"},
            {"label": "Reports", "url": reverse("dashboard:admin_report_user_growth"), "icon": "graph-up"},
            {"label": "Django Admin", "url": reverse("admin:index"), "icon": "gear"},
        ]
        return ctx


# ═══════════════════════════════════════════════════════════════
# M7 — Admin moderation views (FR-052, FR-053, FR-054, FR-055, FR-056)
# ═══════════════════════════════════════════════════════════════


# ─── Employer approvals (FR-053) ─────────────────────────────


class PendingEmployersListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """
    FR-053. Admin reviews pending employer registrations.
    URL: /dashboard/admin/employers/pending/
    """

    template_name = "dashboard/admin/pending_employers.html"
    context_object_name = "pending_employers"
    paginate_by = 20  # NFR-PERF-02

    def get_queryset(self):
        return (
            EmployerProfile.objects.filter(is_approved=False)
            .select_related("user", "company")
            .order_by("user__date_joined")  # oldest pending first
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # One unbound form reused across every row's collapsible reject
        # panel — same pattern as PendingJobsListView.
        ctx["reject_employer_form"] = RejectEmployerForm()
        return ctx


class EmployerActionView(LoginRequiredMixin, AdminRequiredMixin, FormView):
    """
    FR-053. Handles BOTH approve and reject via 'action' kwarg on the URL.
    POST-only — GET makes no sense.
    URL: /dashboard/admin/employers/<int:pk>/action/<str:action>/
        where action in {'approve', 'reject'}
    """

    http_method_names = ["post"]

    def _get_target(self):
        """Same _get_application()-style caching discipline as M5's FormViews."""
        if not hasattr(self, "_target"):
            self._target = get_object_or_404(
                EmployerProfile.objects.select_related("user"),
                pk=self.kwargs["pk"],
            )
        return self._target

    def get_form_class(self):
        action = self.kwargs["action"]
        if action == "approve":
            return ApproveEmployerForm
        if action == "reject":
            return RejectEmployerForm
        raise Http404(f"Unknown employer action: {action}")

    def form_valid(self, form):
        target = self._get_target()
        action = self.kwargs["action"]
        try:
            if action == "approve":
                approve_employer(employer_profile=target, actor=self.request.user)
                messages.success(
                    self.request,
                    f"{target.user.get_full_name() or target.user.username} approved as employer.",
                )
            elif action == "reject":
                reject_employer(
                    employer_profile=target,
                    actor=self.request.user,
                    reason=form.cleaned_data["reason"],
                )
                messages.success(self.request, "Employer registration rejected.")
        except AccountsDomainError as exc:
            messages.error(self.request, str(exc))
        return redirect("dashboard:admin_pending_employers")

    def form_invalid(self, form):
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(self.request, f"{field}: {error}")
        return redirect("dashboard:admin_pending_employers")


# ─── Job approvals (FR-054) ──────────────────────────────────


class PendingJobsListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """FR-054. Admin reviews pending job postings."""

    template_name = "dashboard/admin/pending_jobs.html"
    context_object_name = "pending_jobs"
    paginate_by = 20

    def get_queryset(self):
        return (
            Job.objects.filter(status=Job.Status.PENDING_APPROVAL)
            .select_related("company", "category")
            .order_by("created_at")  # oldest pending first
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # One unbound form reused across every row's collapsible reject
        # panel — each row's own <form action> carries the job's pk/slug,
        # so a single shared instance is sufficient for rendering.
        ctx["reject_job_form"] = RejectJobForm()
        return ctx


class JobActionView(LoginRequiredMixin, AdminRequiredMixin, FormView):
    """
    FR-054. Handles approve/reject/suspend for jobs.
    URL: /dashboard/admin/jobs/<slug:slug>/action/<str:action>/
        where action in {'approve', 'reject', 'suspend'}
    """

    http_method_names = ["post"]

    _ACTION_FORM_MAP = {
        "approve": ApproveJobForm,
        "reject": RejectJobForm,
        "suspend": SuspendJobForm,
    }

    def _get_target(self):
        if not hasattr(self, "_target"):
            self._target = get_object_or_404(
                Job.objects.select_related("company", "category"),
                slug=self.kwargs["slug"],
            )
        return self._target

    def get_form_class(self):
        action = self.kwargs["action"]
        form_class = self._ACTION_FORM_MAP.get(action)
        if form_class is None:
            raise Http404(f"Unknown job action: {action}")
        return form_class

    def form_valid(self, form):
        target = self._get_target()
        action = self.kwargs["action"]
        try:
            if action == "approve":
                approve_job(job=target, actor=self.request.user)
                messages.success(self.request, f"Job '{target.title}' approved and published.")
            elif action == "reject":
                reject_job(job=target, actor=self.request.user, reason=form.cleaned_data["reason"])
                messages.success(self.request, f"Job '{target.title}' rejected.")
            elif action == "suspend":
                suspend_job(job=target, actor=self.request.user, reason=form.cleaned_data["reason"])
                messages.success(self.request, f"Job '{target.title}' suspended.")
        except JobsDomainError as exc:
            messages.error(self.request, str(exc))
        # All three actions redirect to the pending queue — simplest single
        # destination for M7; a per-action redirect can be added later if
        # the workflow calls for it.
        return redirect("dashboard:admin_pending_jobs")

    def form_invalid(self, form):
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(self.request, f"{field}: {error}")
        return redirect("dashboard:admin_pending_jobs")


# ─── User management (FR-052, FR-055) ────────────────────────


class UsersListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """
    FR-052. Admin views all users with filter/search.
    URL: /dashboard/admin/users/
    Query params: ?role=<role>&suspended=<0|1>&q=<search>
    """

    template_name = "dashboard/admin/users_list.html"
    context_object_name = "users"
    paginate_by = 20

    def get_queryset(self):
        qs = User.objects.select_related("job_seeker_profile", "employer_profile").order_by(
            "-date_joined"
        )

        role = self.request.GET.get("role")
        if role in dict(User.Role.choices):
            qs = qs.filter(role=role)

        suspended = self.request.GET.get("suspended")
        if suspended == "1":
            qs = qs.filter(is_suspended=True)
        elif suspended == "0":
            qs = qs.filter(is_suspended=False)

        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(
                Q(username__icontains=q)
                | Q(email__icontains=q)
                | Q(first_name__icontains=q)
                | Q(last_name__icontains=q)
            )

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["role_choices"] = User.Role.choices
        ctx["current_role"] = self.request.GET.get("role", "")
        ctx["current_suspended"] = self.request.GET.get("suspended", "")
        ctx["current_q"] = self.request.GET.get("q", "")
        # Preserve filters across pagination — same pattern as
        # applications/views.py's querystring context var (M5).
        query = self.request.GET.copy()
        query.pop("page", None)
        ctx["querystring"] = query.urlencode()
        return ctx


class UserDetailView(LoginRequiredMixin, AdminRequiredMixin, DetailView):
    """FR-052, FR-055. Admin views full user detail + suspend/reactivate actions."""

    template_name = "dashboard/admin/user_detail.html"
    context_object_name = "target_user"  # 'user' is reserved for request.user

    def get_queryset(self):
        return User.objects.select_related("job_seeker_profile", "employer_profile", "suspended_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Unbound — rendered inline in the suspend action panel. Reactivation
        # needs no form (ReactivateUserForm has zero fields, same pattern as
        # the approve-only confirmation forms).
        ctx["suspend_user_form"] = SuspendUserForm()
        return ctx


class UserActionView(LoginRequiredMixin, AdminRequiredMixin, FormView):
    """
    FR-055. Handles suspend/reactivate for users.
    URL: /dashboard/admin/users/<int:pk>/action/<str:action>/
        where action in {'suspend', 'reactivate'}
    """

    http_method_names = ["post"]

    _ACTION_FORM_MAP = {
        "suspend": SuspendUserForm,
        "reactivate": ReactivateUserForm,
    }

    def _get_target(self):
        if not hasattr(self, "_target"):
            self._target = get_object_or_404(
                User.objects.select_related("job_seeker_profile", "employer_profile"),
                pk=self.kwargs["pk"],
            )
        return self._target

    def get_form_class(self):
        action = self.kwargs["action"]
        form_class = self._ACTION_FORM_MAP.get(action)
        if form_class is None:
            raise Http404(f"Unknown user action: {action}")
        return form_class

    def form_valid(self, form):
        target = self._get_target()
        action = self.kwargs["action"]
        try:
            if action == "suspend":
                suspend_user(user=target, actor=self.request.user, reason=form.cleaned_data["reason"])
                messages.success(self.request, f"User {target.username} suspended.")
            elif action == "reactivate":
                reactivate_user(user=target, actor=self.request.user)
                messages.success(self.request, f"User {target.username} reactivated.")
        except AccountsDomainError as exc:
            messages.error(self.request, str(exc))
        return redirect("dashboard:admin_user_detail", pk=target.pk)

    def form_invalid(self, form):
        target = self._get_target()
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(self.request, f"{field}: {error}")
        return redirect("dashboard:admin_user_detail", pk=target.pk)


# ─── Category CRUD (FR-056) ──────────────────────────────────


class CategoryListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """FR-056. Admin manages job categories."""

    template_name = "dashboard/admin/categories_list.html"
    context_object_name = "categories"
    paginate_by = 20

    def get_queryset(self):
        # Rule 3: annotate + explicit order_by
        return JobCategory.objects.annotate(job_count=Count("jobs")).order_by("name")


class CategoryCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    """FR-056."""

    model = JobCategory
    form_class = JobCategoryForm
    template_name = "dashboard/admin/category_form.html"
    success_url = reverse_lazy("dashboard:admin_categories")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Category '{self.object.name}' created.")
        return response


class CategoryUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    """FR-056."""

    model = JobCategory
    form_class = JobCategoryForm
    template_name = "dashboard/admin/category_form.html"
    success_url = reverse_lazy("dashboard:admin_categories")
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Category '{self.object.name}' updated.")
        return response


class CategoryDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    """
    FR-056. Deletion handled via POST-only confirmation.

    Job.category uses on_delete=PROTECT (per docs/08). If the category
    has jobs, deletion raises ProtectedError — caught here and surfaced
    as messages.error() rather than a 500. Confirmed against Django 5.2's
    actual BaseDeleteView source: form_valid() is where the delete happens
    in this version, not a bare delete() override.
    """

    model = JobCategory
    template_name = "dashboard/admin/category_delete_confirm.html"
    success_url = reverse_lazy("dashboard:admin_categories")
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_context_data(self, **kwargs):
        # Computed once here rather than calling object.jobs.count()
        # repeatedly in the template (Rule 6 discipline — avoid redundant
        # per-render queries for a value needed multiple times on the page).
        ctx = super().get_context_data(**kwargs)
        ctx["job_count"] = self.object.jobs.count()
        return ctx

    def form_valid(self, form):
        self.object = self.get_object()
        try:
            # FR-075: audit write BEFORE delete, in the SAME atomic block —
            # Django sets .pk to None once .delete() runs (verified
            # empirically, Phase 3a), so object_id must be captured while
            # the row still exists. Wrapping both in one transaction means
            # a ProtectedError on delete() rolls back the audit write too,
            # so a failed deletion never leaves behind an audit entry
            # claiming the category was deleted.
            with transaction.atomic():
                before_state = {
                    "name": self.object.name,
                    "slug": self.object.slug,
                    "description": self.object.description,
                }
                write_audit_log(
                    actor=self.request.user,
                    action_type="delete",
                    target=self.object,
                    before_state=before_state,
                    after_state={"deleted": True},
                )
                self.object.delete()
        except ProtectedError:
            # Rule 13: this is correct PROTECT enforcement, not a bug.
            job_count = self.object.jobs.count()
            messages.error(
                self.request,
                f"Cannot delete category '{self.object.name}': {job_count} job(s) currently use it. "
                f"Reassign or delete those jobs first.",
            )
            return redirect("dashboard:admin_categories")
        messages.success(self.request, f"Category '{self.object.name}' deleted.")
        return redirect(self.success_url)


# ═══════════════════════════════════════════════════════════════
# M8a — Audit + Activity log viewers (FR-074, FR-076)
# ═══════════════════════════════════════════════════════════════


class AuditLogListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """
    Admin views the audit trail with filters by actor, action_type,
    and date range.

    FR-076: admin can view the audit trail with filtering by
    actor/date/action type.

    Filters (all optional, applied via GET params):
        ?actor=<user_pk>       — restrict to actions by this admin
        ?action_type=<value>   — restrict to this action_type
        ?date_from=YYYY-MM-DD  — restrict to entries at or after this date
        ?date_to=YYYY-MM-DD    — restrict to entries at or before this date

    URL: /dashboard/admin/audit-log/
    """

    model = AuditLog
    template_name = "dashboard/admin/audit_log.html"
    context_object_name = "audit_entries"
    paginate_by = 30  # NFR-PERF-02; audit logs grow faster than most lists

    def get_queryset(self):
        # select_related('actor') because the template renders
        # entry.actor.username. Meta.ordering ('-created_at') applies;
        # no annotate, so Rule 3 doesn't apply here.
        qs = AuditLog.objects.select_related("actor")

        actor_pk = self.request.GET.get("actor")
        if actor_pk and actor_pk.isdigit():
            qs = qs.filter(actor_id=int(actor_pk))

        # Validate action_type against known choices before filtering —
        # invalid/garbage input is silently ignored rather than raising
        # or being passed through unchecked.
        action_type = self.request.GET.get("action_type", "")
        valid_action_types = {value for value, _ in AuditLog.ACTION_TYPE_CHOICES}
        if action_type in valid_action_types:
            qs = qs.filter(action_type=action_type)

        date_from = _parse_date(self.request.GET.get("date_from"))
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)

        date_to = _parse_date(self.request.GET.get("date_to"))
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        ctx["action_type_choices"] = AuditLog.ACTION_TYPE_CHOICES
        ctx["current_actor"] = self.request.GET.get("actor", "")
        ctx["current_action_type"] = self.request.GET.get("action_type", "")
        ctx["current_date_from"] = self.request.GET.get("date_from", "")
        ctx["current_date_to"] = self.request.GET.get("date_to", "")

        # Admin list for the actor dropdown — small (typically well under
        # 20 admins on a platform this size), so this is a cheap query.
        # Rule 3 doesn't apply (no annotate); ordering is explicit here.
        ctx["admin_list"] = User.objects.filter(role=User.Role.ADMIN).order_by("username")

        # Preserve filters across pagination — same pattern as
        # UsersListView (M7) and applications/views.py's querystring
        # context var (M5).
        query = self.request.GET.copy()
        query.pop("page", None)
        ctx["querystring"] = query.urlencode()

        return ctx


class UserActivityLogView(LoginRequiredMixin, AdminRequiredMixin, DetailView):
    """
    Admin views a specific user's activity log.

    FR-074: admin can view a user's activity log.

    URL: /dashboard/admin/users/<int:pk>/activity/
    """

    model = User
    template_name = "dashboard/admin/user_activity_log.html"
    context_object_name = "target_user"  # 'user' would shadow request.user

    def get_queryset(self):
        # Both profiles are OneToOne (one is always None depending on
        # role), so select_related on both is safe — no cartesian blowup.
        return User.objects.select_related("job_seeker_profile", "employer_profile")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        # Bounded slice, not an unbounded fetch (Rule 6 design) —
        # DetailView doesn't paginate, and 20 entries answers "what has
        # this user been doing recently" without an N+1 or memory concern.
        ctx["activity_entries"] = (
            ActivityLog.objects.filter(user=self.object).order_by("-created_at")[:20]
        )

        # Local import: dashboard must not hard-depend on notifications
        # at module load time (same pattern as jobs/views.py's local
        # import of dashboard.forms.SuspendJobForm).
        from notifications.services import count_unread

        ctx["target_unread_notifications"] = count_unread(user=self.object)

        return ctx


# ═══════════════════════════════════════════════════════════════
# M8b-iii — Admin reports (FR-058, FR-059)
# ═══════════════════════════════════════════════════════════════
#
# 3 separate View subclasses, not a shared base class. Rule 15
# discipline: verified against this file's own convention — every
# one of the 18 classes above inherits directly from Django's own
# mixins/generic views, including EmployerActionView/JobActionView/
# UserActionView, a trio with MORE shared structure than these 3
# reports (identical _ACTION_FORM_MAP/_get_target()/get_form_class()
# shape) that was still written as 3 separate classes. Duplication
# here matches that precedent rather than introducing this file's
# first custom base class.


class UserGrowthReportView(LoginRequiredMixin, AdminRequiredMixin, View):
    """
    FR-058: user growth report over a date range.
    FR-059: CSV export via ?format=csv.

    URL: /dashboard/admin/reports/user-growth/
    URL (CSV): /dashboard/admin/reports/user-growth/?format=csv
    """

    def get(self, request):
        date_from, date_to = self._get_date_range(request)
        report = get_user_growth_report(date_from=date_from, date_to=date_to)

        if request.GET.get("format") == "csv":
            return self._render_csv(report, date_from, date_to)

        return render(
            request,
            "dashboard/admin/report_user_growth.html",
            {"report": report, "date_from": date_from, "date_to": date_to},
        )

    def _get_date_range(self, request):
        """Parse date_from/date_to from GET; default to the last 30 days."""
        today = timezone.now().date()
        default_from = today - timedelta(days=30)
        raw_from = request.GET.get("date_from")
        date_from = _parse_date(raw_from, default=default_from)
        date_to = _parse_date(request.GET.get("date_to"), default=today)
        return date_from, date_to

    def _render_csv(self, report, date_from, date_to):
        """Render report data as a CSV download."""
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="user_growth_{date_from}_{date_to}.csv"'
        )

        writer = csv.writer(response)
        writer.writerow(["Date", "Registrations"])
        writer.writerows(report["csv_rows"])

        return response


class JobPostingsReportView(LoginRequiredMixin, AdminRequiredMixin, View):
    """
    FR-058: job postings report over a date range.
    FR-059: CSV export via ?format=csv.

    URL: /dashboard/admin/reports/job-postings/
    URL (CSV): /dashboard/admin/reports/job-postings/?format=csv
    """

    def get(self, request):
        date_from, date_to = self._get_date_range(request)
        report = get_job_postings_report(date_from=date_from, date_to=date_to)

        if request.GET.get("format") == "csv":
            return self._render_csv(report, date_from, date_to)

        return render(
            request,
            "dashboard/admin/report_job_postings.html",
            {"report": report, "date_from": date_from, "date_to": date_to},
        )

    def _get_date_range(self, request):
        today = timezone.now().date()
        default_from = today - timedelta(days=30)
        raw_from = request.GET.get("date_from")
        date_from = _parse_date(raw_from, default=default_from)
        date_to = _parse_date(request.GET.get("date_to"), default=today)
        return date_from, date_to

    def _render_csv(self, report, date_from, date_to):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="job_postings_{date_from}_{date_to}.csv"'
        )

        writer = csv.writer(response)
        writer.writerow(["Date", "Jobs Posted"])
        writer.writerows(report["csv_rows"])

        return response


class ApplicationVolumeReportView(
    LoginRequiredMixin, AdminRequiredMixin, View,
):
    """
    FR-058: application volume report over a date range.
    FR-059: CSV export via ?format=csv.

    URL: /dashboard/admin/reports/applications/
    URL (CSV): /dashboard/admin/reports/applications/?format=csv
    """

    def get(self, request):
        date_from, date_to = self._get_date_range(request)
        report = get_application_volume_report(
            date_from=date_from, date_to=date_to,
        )

        if request.GET.get("format") == "csv":
            return self._render_csv(report, date_from, date_to)

        return render(
            request,
            "dashboard/admin/report_applications.html",
            {"report": report, "date_from": date_from, "date_to": date_to},
        )

    def _get_date_range(self, request):
        today = timezone.now().date()
        default_from = today - timedelta(days=30)
        raw_from = request.GET.get("date_from")
        date_from = _parse_date(raw_from, default=default_from)
        date_to = _parse_date(request.GET.get("date_to"), default=today)
        return date_from, date_to

    def _render_csv(self, report, date_from, date_to):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="applications_{date_from}_{date_to}.csv"'
        )

        writer = csv.writer(response)
        writer.writerow(["Date", "Applications Submitted"])
        writer.writerows(report["csv_rows"])

        return response


# ═══════════════════════════════════════════════════════════════
# M10 Phase 2 — Company management
# ═══════════════════════════════════════════════════════════════


class CompanyListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """
    Admin views all companies with filters and search.
    URL: /dashboard/admin/companies/
    Query params: ?industry=<text>&approved=<yes|no>&q=<search>

    Company.industry is a freeform CharField (no Company.Industry
    choices class exists — verified against companies/models.py before
    writing this filter; the enum-based filter a first draft of this
    view assumed would have raised AttributeError on the very first
    request). The industry filter dropdown is populated from distinct
    values actually in use, not a fixed choice list.
    """

    model = Company
    template_name = "dashboard/admin/companies_list.html"
    context_object_name = "companies"
    paginate_by = 20

    def get_queryset(self):
        qs = (
            Company.objects.select_related("employer_profile__user")
            .annotate(job_count=Count("jobs"))
            .order_by("-created_at")
        )

        industry = self.request.GET.get("industry", "").strip()
        if industry:
            qs = qs.filter(industry=industry)

        approved = self.request.GET.get("approved", "")
        if approved == "yes":
            qs = qs.filter(employer_profile__is_approved=True)
        elif approved == "no":
            qs = qs.filter(employer_profile__is_approved=False)

        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(name__icontains=q)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["industries"] = (
            Company.objects.exclude(industry="")
            .order_by("industry")
            .values_list("industry", flat=True)
            .distinct()
        )
        ctx["current_industry"] = self.request.GET.get("industry", "")
        ctx["current_approved"] = self.request.GET.get("approved", "")
        ctx["current_q"] = self.request.GET.get("q", "")
        query = self.request.GET.copy()
        query.pop("page", None)
        ctx["querystring"] = query.urlencode()
        return ctx


class CompanyDetailView(LoginRequiredMixin, AdminRequiredMixin, DetailView):
    """Admin: full company detail, including its jobs."""

    model = Company
    template_name = "dashboard/admin/company_detail.html"
    context_object_name = "company"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["jobs"] = self.object.jobs.select_related("category").order_by("-created_at")[:20]
        return ctx


class CompanyUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    """
    Admin: edit company details.

    Reuses companies.forms.CompanyForm (Rule 8) rather than an inline
    fields=[...] list — CompanyForm already exists for the employer's
    own company_form.html, is BootstrapFormMixin-styled to match every
    other admin form on this page, and already covers logo upload,
    which a from-scratch field list would otherwise have dropped.
    """

    model = Company
    form_class = CompanyForm
    template_name = "dashboard/admin/company_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_success_url(self):
        return reverse("dashboard:admin_company_detail", kwargs={"slug": self.object.slug})

    def form_valid(self, form):
        before_state = {
            "name": self.object.name,
            "industry": self.object.industry,
            "size": self.object.size,
            "website": self.object.website,
            "address": self.object.address,
        }
        response = super().form_valid(form)
        write_audit_log(
            actor=self.request.user,
            action_type="update",
            target=self.object,
            before_state=before_state,
            after_state={
                "name": self.object.name,
                "industry": self.object.industry,
                "size": self.object.size,
                "website": self.object.website,
                "address": self.object.address,
            },
        )
        messages.success(self.request, f"Company '{self.object.name}' updated.")
        return response


class CompanyDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    """
    Admin: delete a company (with confirmation + PROTECT handling).

    Job.company uses on_delete=CASCADE (not PROTECT — verified against
    jobs/models.py), so deleting a company deletes its jobs too, not a
    ProtectedError. The confirmation page surfaces the job count so an
    admin doesn't delete a company's job history by accident; the
    try/except ProtectedError is kept as defensive belt-and-braces
    consistent with CategoryDeleteView's pattern, in case a future
    on_delete change ever tightens this.
    """

    model = Company
    template_name = "dashboard/admin/company_delete_confirm.html"
    success_url = reverse_lazy("dashboard:admin_companies")
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["job_count"] = self.object.jobs.count()
        return ctx

    def form_valid(self, form):
        self.object = self.get_object()
        company_name = self.object.name
        try:
            with transaction.atomic():
                before_state = {"name": self.object.name, "slug": self.object.slug}
                write_audit_log(
                    actor=self.request.user,
                    action_type="delete",
                    target=self.object,
                    before_state=before_state,
                    after_state={"deleted": True},
                )
                self.object.delete()
            messages.success(self.request, f"Company '{company_name}' deleted.")
        except ProtectedError:
            job_count = self.object.jobs.count()
            messages.error(
                self.request,
                f"Cannot delete '{company_name}': {job_count} job(s) currently exist for this "
                f"company. Archive or delete jobs first.",
            )
            return redirect("dashboard:admin_company_detail", slug=self.object.slug)
        return redirect(self.success_url)


# ═══════════════════════════════════════════════════════════════
# M10 Phase 2 — Skills management
# ═══════════════════════════════════════════════════════════════


class SkillListView(LoginRequiredMixin, AdminRequiredMixin, ListView):
    """Admin: list all skills with job usage count.
    URL: /dashboard/admin/skills/"""

    model = Skill
    template_name = "dashboard/admin/skills_list.html"
    context_object_name = "skills"
    paginate_by = 30

    def get_queryset(self):
        return Skill.objects.annotate(job_count=Count("jobs")).order_by("-job_count", "name")


class SkillCreateView(LoginRequiredMixin, AdminRequiredMixin, CreateView):
    model = Skill
    form_class = SkillForm
    template_name = "dashboard/admin/skill_form.html"
    success_url = reverse_lazy("dashboard:admin_skills")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Skill '{self.object.name}' created.")
        return response


class SkillUpdateView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = Skill
    form_class = SkillForm
    template_name = "dashboard/admin/skill_form.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("dashboard:admin_skills")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Skill '{self.object.name}' updated.")
        return response


class SkillDeleteView(LoginRequiredMixin, AdminRequiredMixin, DeleteView):
    """
    Skill has no on_delete=PROTECT anywhere (Job.required_skills is a
    plain ManyToManyField — verified against jobs/models.py; M2M
    deletion just drops the join rows, never raises ProtectedError).
    The try/except is kept anyway, consistent with every other
    delete-with-usage-count view in this file, in case that ever
    changes; it is not currently reachable.
    """

    model = Skill
    template_name = "dashboard/admin/skill_delete_confirm.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    success_url = reverse_lazy("dashboard:admin_skills")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["job_count"] = self.object.jobs.count()
        return ctx

    def form_valid(self, form):
        self.object = self.get_object()
        skill_name = self.object.name
        try:
            with transaction.atomic():
                write_audit_log(
                    actor=self.request.user,
                    action_type="delete",
                    target=self.object,
                    before_state={"name": self.object.name, "slug": self.object.slug},
                    after_state={"deleted": True},
                )
                self.object.delete()
            messages.success(self.request, f"Skill '{skill_name}' deleted.")
        except ProtectedError:
            job_count = self.object.jobs.count()
            messages.error(
                self.request, f"Cannot delete '{skill_name}': used by {job_count} job(s)."
            )
        return redirect(self.success_url)


# ═══════════════════════════════════════════════════════════════
# M10 Phase 2 — Announcements
# ═══════════════════════════════════════════════════════════════


class AnnouncementCreateView(LoginRequiredMixin, AdminRequiredMixin, FormView):
    """
    Admin broadcasts an in-app (+ email, per notify()'s existing
    delivery logic) message to all users or one role.

    admin.announcement was added to Notification.NOTIFICATION_TYPES
    (notifications/models.py) — verified this does NOT require a
    migration: notify() calls Notification.objects.create() directly,
    never form.full_clean(), and Django's CharField choices= is a
    presentation-layer constraint only, not a DB-level one. Confirmed
    empirically with makemigrations --check before relying on it.
    """

    template_name = "dashboard/admin/announcement_form.html"
    form_class = AnnouncementForm
    success_url = reverse_lazy("dashboard:admin_home")

    def form_valid(self, form):
        audience = form.cleaned_data["audience"]
        title = form.cleaned_data["title"]
        message = form.cleaned_data["message"]

        users = User.objects.all() if audience == "all" else User.objects.filter(role=audience)

        count = 0
        for user in users:
            notify(user=user, type="admin.announcement", message=f"{title}\n\n{message}", related_url="")
            count += 1

        messages.success(self.request, f"Announcement sent to {count} user(s).")
        return super().form_valid(form)


# ═══════════════════════════════════════════════════════════════
# M10 Phase 2 — Site settings
# ═══════════════════════════════════════════════════════════════


class SiteSettingsView(LoginRequiredMixin, AdminRequiredMixin, UpdateView):
    model = SiteSettings
    form_class = SiteSettingsForm
    template_name = "dashboard/admin/site_settings.html"
    success_url = reverse_lazy("dashboard:admin_site_settings")

    def get_object(self, queryset=None):
        return SiteSettings.load()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Site settings updated.")
        return response


# ═══════════════════════════════════════════════════════════════
# M10 Phase 2 — Bulk actions
# ═══════════════════════════════════════════════════════════════


class BulkActionView(LoginRequiredMixin, AdminRequiredMixin, View):
    """
    Universal bulk action handler for admin list pages (pending
    employers, pending jobs). Each item is processed in its own
    transaction.atomic() block so one bad row doesn't roll back an
    otherwise-successful batch — success_count/error_count surfaces
    partial failure rather than hiding it.

    reject_employer/reject_job both require a non-empty `reason`
    (verified against accounts/services/moderation.py and
    jobs/services.py before writing this) — reject-type actions read
    request.POST.get("reason") and fail the whole batch with a single
    message if it's blank, rather than silently substituting a
    placeholder reason with no real audit value.
    """

    http_method_names = ["post"]

    ACTIONS = {
        "approve_employers": "_approve_employers",
        "reject_employers": "_reject_employers",
        "approve_jobs": "_approve_jobs",
        "reject_jobs": "_reject_jobs",
    }

    def post(self, request):
        action = request.POST.get("action")
        target_ids = request.POST.getlist("selected_ids")
        referer = request.META.get("HTTP_REFERER") or reverse("dashboard:admin_home")

        if not target_ids:
            messages.warning(request, "No items selected.")
            return redirect(referer)

        if action not in self.ACTIONS:
            messages.error(request, "Invalid action.")
            return redirect(referer)

        if action in ("reject_employers", "reject_jobs") and not request.POST.get("reason", "").strip():
            messages.error(request, "A reason is required for reject actions.")
            return redirect(referer)

        handler = getattr(self, self.ACTIONS[action])
        success_count, error_count = handler(target_ids, request.user, request.POST.get("reason", ""))

        if success_count > 0:
            messages.success(request, f"Successfully processed {success_count} item(s).")
        if error_count > 0:
            messages.warning(request, f"{error_count} item(s) could not be processed.")

        return redirect(referer)

    def _approve_employers(self, ids, actor, reason):
        success, errors = 0, 0
        for emp_id in ids:
            try:
                with transaction.atomic():
                    emp = EmployerProfile.objects.get(pk=emp_id)
                    approve_employer(actor=actor, employer_profile=emp)
                success += 1
            except Exception:
                errors += 1
        return success, errors

    def _reject_employers(self, ids, actor, reason):
        success, errors = 0, 0
        for emp_id in ids:
            try:
                with transaction.atomic():
                    emp = EmployerProfile.objects.get(pk=emp_id)
                    reject_employer(actor=actor, employer_profile=emp, reason=reason)
                success += 1
            except Exception:
                errors += 1
        return success, errors

    def _approve_jobs(self, ids, actor, reason):
        success, errors = 0, 0
        for job_id in ids:
            try:
                with transaction.atomic():
                    job = Job.objects.get(pk=job_id)
                    approve_job(actor=actor, job=job)
                success += 1
            except Exception:
                errors += 1
        return success, errors

    def _reject_jobs(self, ids, actor, reason):
        success, errors = 0, 0
        for job_id in ids:
            try:
                with transaction.atomic():
                    job = Job.objects.get(pk=job_id)
                    reject_job(actor=actor, job=job, reason=reason)
                success += 1
            except Exception:
                errors += 1
        return success, errors
