from django.urls import path

from dashboard import views

app_name = "dashboard"

urlpatterns = [
    path("", views.DashboardRedirectView.as_view(), name="home"),
    path("seeker/", views.JobSeekerDashboardView.as_view(), name="job_seeker"),
    path("employer/", views.EmployerDashboardView.as_view(), name="employer"),
    path(
        "employer/pending/",
        views.EmployerPendingApprovalView.as_view(),
        name="employer_pending",
    ),
    path("admin/", views.AdminDashboardView.as_view(), name="admin_home"),
    # ═══════════════════════════════════════════════════════════
    # M7 — Admin moderation URLs
    # ═══════════════════════════════════════════════════════════
    # Employer approvals (FR-053)
    path(
        "admin/employers/pending/",
        views.PendingEmployersListView.as_view(),
        name="admin_pending_employers",
    ),
    path(
        "admin/employers/<int:pk>/action/<str:action>/",
        views.EmployerActionView.as_view(),
        name="admin_employer_action",
    ),
    # Job approvals (FR-054)
    path(
        "admin/jobs/pending/",
        views.PendingJobsListView.as_view(),
        name="admin_pending_jobs",
    ),
    path(
        "admin/jobs/<slug:slug>/action/<str:action>/",
        views.JobActionView.as_view(),
        name="admin_job_action",
    ),
    # User management (FR-052, FR-055)
    path("admin/users/", views.UsersListView.as_view(), name="admin_users"),
    path("admin/users/<int:pk>/", views.UserDetailView.as_view(), name="admin_user_detail"),
    path(
        "admin/users/<int:pk>/action/<str:action>/",
        views.UserActionView.as_view(),
        name="admin_user_action",
    ),
    # Category CRUD (FR-056)
    path("admin/categories/", views.CategoryListView.as_view(), name="admin_categories"),
    path("admin/categories/new/", views.CategoryCreateView.as_view(), name="admin_category_create"),
    path(
        "admin/categories/<slug:slug>/edit/",
        views.CategoryUpdateView.as_view(),
        name="admin_category_edit",
    ),
    path(
        "admin/categories/<slug:slug>/delete/",
        views.CategoryDeleteView.as_view(),
        name="admin_category_delete",
    ),
    # M8a — Audit + Activity log viewers (FR-074, FR-076)
    path(
        "admin/audit-log/",
        views.AuditLogListView.as_view(),
        name="admin_audit_log",
    ),
    path(
        "admin/users/<int:pk>/activity/",
        views.UserActivityLogView.as_view(),
        name="admin_user_activity",
    ),
    # M8b-iii — Admin reports (FR-058, FR-059)
    path(
        "admin/reports/user-growth/",
        views.UserGrowthReportView.as_view(),
        name="admin_report_user_growth",
    ),
    path(
        "admin/reports/job-postings/",
        views.JobPostingsReportView.as_view(),
        name="admin_report_job_postings",
    ),
    path(
        "admin/reports/applications/",
        views.ApplicationVolumeReportView.as_view(),
        name="admin_report_applications",
    ),
    # ═══════════════════════════════════════════════════════════
    # M10 Phase 2 — Company management
    # ═══════════════════════════════════════════════════════════
    path("admin/companies/", views.CompanyListView.as_view(), name="admin_companies"),
    path(
        "admin/companies/<slug:slug>/",
        views.CompanyDetailView.as_view(),
        name="admin_company_detail",
    ),
    path(
        "admin/companies/<slug:slug>/edit/",
        views.CompanyUpdateView.as_view(),
        name="admin_company_edit",
    ),
    path(
        "admin/companies/<slug:slug>/delete/",
        views.CompanyDeleteView.as_view(),
        name="admin_company_delete",
    ),
    # M10 Phase 2 — Skills management
    path("admin/skills/", views.SkillListView.as_view(), name="admin_skills"),
    path("admin/skills/new/", views.SkillCreateView.as_view(), name="admin_skill_create"),
    path(
        "admin/skills/<slug:slug>/edit/",
        views.SkillUpdateView.as_view(),
        name="admin_skill_edit",
    ),
    path(
        "admin/skills/<slug:slug>/delete/",
        views.SkillDeleteView.as_view(),
        name="admin_skill_delete",
    ),
    # M10 Phase 2 — Announcements
    path(
        "admin/announcements/",
        views.AnnouncementCreateView.as_view(),
        name="admin_announcements",
    ),
    # M10 Phase 2 — Site settings
    path(
        "admin/site-settings/",
        views.SiteSettingsView.as_view(),
        name="admin_site_settings",
    ),
    # M10 Phase 2 — Bulk actions
    path("admin/bulk-action/", views.BulkActionView.as_view(), name="admin_bulk_action"),
]
