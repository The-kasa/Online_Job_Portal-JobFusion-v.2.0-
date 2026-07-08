# M6 — Role-Based Dashboards (MVP) — Verification Checklist

**Milestone:** M6
**Date completed:** 2026-07-05
**Total FRs addressed:** 3 (FR-048, FR-049, FR-050)
**FRs explicitly deferred:** 1 (FR-051 — Chart.js analytics to M8)
**Total NFRs touched:** NFR-PERF-02, NFR-PERF-03, NFR-SEC-05

## Functional Requirements

### FR-048 — Employer dashboard shows total/active/closed jobs and applications
- **Actor:** Employer | **Priority:** M
- **Implementation:** `dashboard/services.py:123` — `get_employer_stats()`
- **View:** `dashboard/views.py:67` — `EmployerDashboardView(LoginRequiredMixin, EmployerRequiredMixin, TemplateView)`; second-layer approval guard at `dashboard/views.py:79`; `get_context_data()` at line 88
- **Template:** `dashboard/templates/dashboard/employer_dashboard.html` (job stats tiles, application stats tiles, recent applicants, upcoming interviews, top-performing jobs, company snapshot)
- **Test evidence:**
  - `dashboard/tests/test_services.py:271` — `EmployerStatsTests` (6 tests: empty state, cross-company isolation, closed-jobs definition, 7-day window, top-performing ordering, query bound)
  - `dashboard/tests/test_views.py:72` — `EmployerDashboardViewTests` (4 tests)
- **Manual verification:** Phase 3 rich-fixture rendering (200 for empty employer state); Phase 4 navbar integration confirmed live
- **Status:** ✅

### FR-049 — Job seeker dashboard shows profile %, applied/saved, interviews, recommended
- **Actor:** Job Seeker | **Priority:** M
- **Implementation:** `dashboard/services.py:78` — `get_job_seeker_stats()`; recommendation logic isolated in `dashboard/services.py:44` — `_recommended_jobs()`
- **View:** `dashboard/views.py:56` — `JobSeekerDashboardView(LoginRequiredMixin, JobSeekerRequiredMixin, TemplateView)`
- **Template:** `dashboard/templates/dashboard/job_seeker_dashboard.html` (profile completion bar, 4 stat tiles, upcoming interviews, recent applications, recommended jobs)
- **`saved_jobs_count` stub explicitly cited:** `dashboard/services.py` line 119 area returns `"saved_jobs_count": 0` with a `TODO(M8): replace with core.services.count_saved_jobs(profile=profile)` comment — not silently omitted, a real stub with a named target function
- **Test evidence:**
  - `dashboard/tests/test_services.py:127` — `JobSeekerStatsTests` (7 tests: empty state, application counts, upcoming-interviews future-only filter, count-before-slice bug guard, top-5 recency, saved-jobs stub, query bound)
  - `dashboard/tests/test_services.py:38` — `RecommendedJobsTests` (7 tests covering skill-match, fallback, expiry, published-only, no-duplicates, capped limit)
  - `dashboard/tests/test_views.py:11` — `JobSeekerDashboardViewTests` (6 tests)
- **Manual verification:** Phase 3 rich-fixture test (3 applications + 1 future interview, all counts and badges verified live)
- **Status:** ✅

### FR-050 — Admin dashboard shows platform-wide counts
- **Actor:** Admin | **Priority:** M
- **Implementation:** `dashboard/services.py:186` — `get_admin_stats()`
- **View:** `dashboard/views.py:106` — `AdminDashboardView(LoginRequiredMixin, AdminRequiredMixin, TemplateView)`
- **Template:** `dashboard/templates/dashboard/admin_dashboard.html` (user/content stat tiles, pending-approvals two-column layout, recent-activity 7-day card, suspended-users alert)
- **`suspended_users_count` proxy explicitly cited:** `dashboard/services.py` (inside `get_admin_stats`) uses `User.objects.filter(is_active=False).count()` with a comment naming the exact M7 migration target (`User.is_suspended`) — documented, not silent
- **Test evidence:**
  - `dashboard/tests/test_services.py:369` — `AdminStatsTests` (7 tests: empty state, role counts, suspended proxy, pending-approvals cap-at-10, category breakdown published-only, 7-day boundary, query bound)
  - `dashboard/tests/test_views.py:124` — `AdminDashboardViewTests` (4 tests)
- **Manual verification:** Phase 4 live smoke test — seeded 2 pending employers + 1 pending job, confirmed navbar badge showed "3"
- **Status:** ✅

### FR-051 — Dashboards render Chart.js charts for trends
- **Status:** ⏸ DEFERRED to M8
- **Rationale:** per `docs/05_mvp_scope.md`, "Dashboards start as simple stat displays (MVP) and only get charts once there's real data flowing through the MVP modules to visualize."
- **Placeholder:** an analytics card is present in all 4 dashboard templates (`job_seeker_dashboard.html`, `employer_dashboard.html`, `admin_dashboard.html` — `employer_pending.html` has no stats, correctly has no placeholder either) — bordered card, plain text "Analytics visualization — coming soon," no `<canvas>` element, no Chart.js `<script>` tag anywhere in the codebase yet. Clean plug-in point for M8.

## Non-Functional Requirements

### NFR-PERF-02 — Pagination on list views
- Dashboard lists are intentionally small and capped (top 5 or top 10 per section — `[:5]`/`[:10]` slices throughout `dashboard/services.py`), not paginated — this matches the "dashboard is a summary view" design, not a browsable list. Full pagination remains on `applications:mine`/`applications:job_applicants` (M5), which dashboards link out to for the complete view.
- **Status:** ✅ (by design — summary counts capped, not paginated; full lists paginated elsewhere)

### NFR-PERF-03 — Indexed fields for frequently filtered columns
- Evidence: reuses `Application.Meta.indexes` on `status`, `applied_at`, `(job, status)` (from M5, `applications/models.py:34-37`) and `Job.Meta.indexes` on `status`, `job_type`, `location` (from M4, `jobs/models.py:80-84`) — every dashboard service filter (`status=...`, `applied_at__gte=...`) hits an indexed column.
- Query verification: 3 service-level `assertNumQueries` bounds (9/13/12) + 2 context-processor bounds (0/2), all stable under scale (verified with 10-row seeds against each).
- **Status:** ✅

### NFR-SEC-05 — RBAC at view level, not template hiding
- Evidence: `dashboard/permissions.py` (thin re-export, 19 lines) + `accounts/permissions.py`'s three mixins, composed directly into `JobSeekerDashboardView`/`EmployerDashboardView`/`AdminDashboardView`'s class bases — never a template-only `{% if %}` gate.
- Test evidence: `dashboard/tests/test_permissions.py` — 23 tests across 5 classes, includes the Rule 9 verification `AdminDashboardPermissionTests.test_superuser_without_admin_role_gets_403` (`dashboard/tests/test_permissions.py:92`)
- Manual verification: Phase 2 live 302→500 dispatch chain (unauthenticated → login; each of 4 roles → correct redirect → `TemplateDoesNotExist` before Phase 3 templates existed, proving the full auth→routing→view chain)
- **Status:** ✅

## Codified Rules Verified in M6

### Rule 1 (multiline template comments)
- Applied: `admin_dashboard.html` (3 uses, e.g. line 10 for the suspended-users design note, lines 47/67/106 for "Temporary until M7" breadcrumbs) and `_stat_tile.html` (line 1, usage docstring). **Correction to the draft**: `employer_dashboard.html` has no multi-line comments at all (no Rule 1 citation needed there — verified by direct grep, zero matches).
- **Status:** ✅

### Rule 2 (reverse accessors pre-scoped in services)
- Applied: every dashboard template iterates `stats.xxx` (pre-scoped in `dashboard/services.py`) — confirmed zero occurrences of `user.applications` / `.filter(` reverse-accessor patterns in any of the 4 dashboard templates.
- **Status:** ✅

### Rule 3 (annotate + explicit order_by)
- Applied: `top_performing_jobs` (`dashboard/services.py:164-165`) chains `annotate_applicant_counts(queryset=jobs).order_by("-applicant_count")[:5]`; `jobs_by_category` (`dashboard/services.py:229-236`) chains `.values().annotate(count=Count("id")).order_by("-count")`.
- Test evidence: `dashboard/tests/test_services.py` — `EmployerStatsTests.test_top_performing_jobs_ordered_by_applicant_count_desc`, `AdminStatsTests.test_jobs_by_category_only_published`
- **Status:** ✅

### Rule 6 (assertNumQueries bounds)
- Applied: 5 tests (3 services + 2 context processors) with documented breakdowns in-line as docstrings.
- Bounds: 9 / 13 / 12 (seeker / employer / admin services); 0 / 2 (notifications / admin-workload context processors)
- **Status:** ✅

### Rule 7 (all test_func branches exercised)
- Applied: `dashboard/tests/test_permissions.py` exhaustively covers every role × view combination (seeker/employer/admin/anonymous × 4 views), including the superuser-≠-admin edge case.
- Coverage: `dashboard/permissions.py` at 100%.
- **Status:** ✅

### Rule 8 (honor prior-milestone seams) — NEW IN M6
- Applied: `accounts/views.py:100-101` — `RedirectAfterLoginView.get()` modified with a one-line change (`accounts:account_home` → `dashboard:home`) rather than orphaning the view by redirecting `LOGIN_REDIRECT_URL` elsewhere.
- **Status:** ✅

### Rule 9 (codebase security model precedence) — NEW IN M6
- Applied: `dashboard/views.py:22-52` (`DashboardRedirectView.get()`) does not route on `is_superuser`; only `role == User.Role.ADMIN` reaches the admin dashboard, matching `AdminRequiredMixin`'s actual (sole) gate.
- Test evidence: `dashboard/tests/test_permissions.py:92` area — `AdminDashboardPermissionTests.test_superuser_without_admin_role_gets_403`
- **Status:** ✅

## Coverage Summary

| App | Coverage | Notes |
|---|---|---|
| dashboard/ | 100% | Every file — services, views, permissions, context_processors, urls, apps, admin, models |
| applications/ | 99% | Unchanged from M5 (only `factories.py` extended with `make_admin()`) |
| accounts/ | 91% | No regression; 1 file touched (`RedirectAfterLoginView.get()` one-line change) |
| jobs/ | 86-100% across files | No regression |
| companies/ | 97-100% | No regression |
| core/ | 92-100% | No regression |

## Test Suite Summary

| Metric | Before M6 | After M6 | Delta |
|---|---|---|---|
| Total tests | 114 | 192 | +78 |
| Runtime | ~67-72s | ~110s | +38-43s |
| dashboard/ coverage | N/A | 100% | new |
| flake8 status | clean | clean | — |

## Query Count Contract Documented

| Service / processor | Bound | Breakdown |
|---|---|---|
| `get_job_seeker_stats` | 9 | 4 status counts + upcoming-count + upcoming-slice + recent-slice + skills-exists + fallback-slice |
| `get_employer_stats` | 13 | 10 individual `.count()` calls + recent-applicants slice + upcoming-interviews slice + top-performing annotate |
| `get_admin_stats` | 12 | 1 user aggregate + suspended count + 2 pending-approval slices + 4 simple counts + 3 recent-7d counts + 1 category aggregate |
| `notifications_context` | 0 | Pure stub (M8 wiring point) |
| `admin_workload_context` | 2 | Two indexed `.count()` calls (pending employers + pending jobs) |

**M9 optimization candidate flagged for review:**
`get_employer_stats` at 13 queries — the 10 individual `.count()` calls could collapse to 1 `.aggregate()` with `Case`/`When` filters (`get_admin_stats` already uses this exact pattern for its user counts). Not a P0 for M6 — the bound is stable and tested; noted for M9 hardening.

## Deferred to Future Milestones

- **FR-051 Chart.js visualizations** — M8 scope. Placeholder cards in place across all 3 stats-bearing dashboard templates.
- **`User.is_suspended` dedicated field** — M7 scope. M6 uses `is_active=False` as proxy with an explicit code comment and migration-plan pointer.
- **`notifications_context` real wiring** — M8 scope. `TODO(M8)` comment in `dashboard/context_processors.py` names the exact target function (`notifications.services.count_unread`).
- **In-app admin approval UI** — M7 scope. Admin dashboard's pending-approvals sections link to Django admin change pages with `Temporary until M7` breadcrumbs in the template.
- **`saved_jobs_count` real wiring** — M8 scope. `TODO(M8)` in `get_job_seeker_stats` names `core.services.count_saved_jobs`.

## Sign-Off

Verified against:
- `docs/02_functional_requirements.md` (FR-048, FR-049, FR-050, FR-051)
- `docs/03_non_functional_requirements.md` (NFR-PERF-02, NFR-PERF-03, NFR-SEC-05)
- `docs/05_mvp_scope.md` (Chart.js deferral matches MVP boundary)
- `docs/07_architecture.md` (dashboard app model-free constraint honored)
- `docs/milestones/M5_completion_summary.md` (Rules 1–7 inherited; Rules 8–9 added)

Ready for M7 (Admin in-app UI).
