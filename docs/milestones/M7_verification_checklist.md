# M7 — Admin Module (In-App UI) — Verification Checklist

**Milestone:** M7
**Date completed:** 2026-07-06
**Total FRs addressed:** 5 (FR-052 through FR-056)
**FRs explicitly deferred:** 1 (FR-057 — system-wide settings)
**Total NFRs touched:** NFR-REL-03, NFR-SEC-05, NFR-PERF-02, NFR-PERF-03

## Functional Requirements

### FR-052 — Admin views/manages all users
- **Actor:** Admin | **Priority:** M
- **Implementation:** `dashboard/views.py:318` — `UsersListView(LoginRequiredMixin, AdminRequiredMixin, ListView)` (`get_queryset` at line 329 handles role/suspension/search filtering); `dashboard/views.py:369` — `UserDetailView(LoginRequiredMixin, AdminRequiredMixin, DetailView)`
- **Templates:** `dashboard/templates/dashboard/admin/users_list.html`, `dashboard/templates/dashboard/admin/user_detail.html`
- **Test evidence:**
  - `dashboard/tests/test_admin_permissions.py:169` — `UsersListPermissionTests`; `:200` — `UserDetailPermissionTests` (5 states each)
  - `dashboard/tests/test_admin_views.py:66` — `UsersListQueryCountTests`; `:306` — `UsersListViewFilterTests` (role/suspension/search/invalid-role/pagination-preserves-filters); `:206` — `UserDetailViewRule16Tests` (populated + empty `suspended_by` states)
- **Manual verification:** Phase 5a rich-fixture live render (populated + empty suspension states)
- **Status:** ✅

### FR-053 — Admin approves/rejects employer registrations
- **Actor:** Admin | **Priority:** M
- **Implementation:** `accounts/services.py:108` — `approve_employer(*, employer_profile, actor)`; `accounts/services.py:159` — `reject_employer(*, employer_profile, actor, reason)` (deletes `EmployerProfile` via `user.delete()` cascade, log entry written before deletion)
- **View:** `dashboard/views.py:152` — `PendingEmployersListView(LoginRequiredMixin, AdminRequiredMixin, ListView)`; `dashboard/views.py:177` — `EmployerActionView(LoginRequiredMixin, AdminRequiredMixin, FormView)` (dispatches approve/reject via `action` URL kwarg, `form_valid` at line 204)
- **Template:** `dashboard/templates/dashboard/admin/pending_employers.html`
- **Test evidence:**
  - Service layer: `dashboard/tests/test_admin_services.py:40` — `ApproveEmployerTests` (4 tests incl. transaction atomicity); `:94` — `RejectEmployerTests` (4 tests incl. reason-captured-before-deletion via `assertLogs`)
  - Permissions: `dashboard/tests/test_admin_permissions.py:37` — `PendingEmployersPermissionTests`; `:70` — `EmployerActionPermissionTests`
  - Views: `dashboard/tests/test_admin_views.py:365` — `EmployerActionViewTests` (approve/reject/empty-reason/unknown-action/GET-405/domain-error)
- **Manual verification:** Phase 5a inline-collapse reject form live render
- **Status:** ✅

### FR-054 — Admin approves/rejects/suspends job postings
- **Actor:** Admin | **Priority:** M
- **Implementation:** `jobs/services.py:65` — `approve_job(*, job, actor)`; `jobs/services.py:110` — `reject_job(*, job, actor, reason)`; `jobs/services.py:164` — `suspend_job(*, job, actor, reason)`. `Job.Status.SUSPENDED` enum member at `jobs/models.py:50`; dedicated `Job.suspension_reason` field at `jobs/models.py:90` (distinct from `Job.rejection_reason` per Rule 12)
- **View:** `dashboard/views.py:235` — `PendingJobsListView`; `dashboard/views.py:258` — `JobActionView` (dispatches approve/reject/suspend, `form_valid` at line 288). Admin-only inline suspend form on the public job detail page: `jobs/views.py:124` (`ctx["suspend_job_form"]`, gated on `role == "admin"` and `status == PUBLISHED`), rendered at `jobs/templates/jobs/job_detail.html:32-45`
- **Template:** `dashboard/templates/dashboard/admin/pending_jobs.html`; rejection/suspension banners at `jobs/templates/jobs/job_detail.html:16-23`
- **Test evidence:**
  - Service layer: `dashboard/tests/test_admin_services.py:259` — `ApproveJobTests`; `:295` — `RejectJobTests`; `:323` — `SuspendJobTests` (incl. `test_suspension_and_rejection_reasons_are_separate_fields`)
  - Permissions: `dashboard/tests/test_admin_permissions.py:104` — `PendingJobsPermissionTests`; `:135` — `JobActionPermissionTests`
  - Views: `dashboard/tests/test_admin_views.py:464` — `JobActionViewTests`; `dashboard/tests/test_admin_views.py:638` — `AdminTemplateRenderingTests` (job-detail suspend-form 4-combination gate: admin+published visible, admin+draft 404s, non-admin hidden, anonymous hidden)
- **Manual verification:** Phase 4b live render of rejection/suspension banners on `job_detail.html`
- **Status:** ✅

### FR-055 — Admin suspends/reactivates user accounts
- **Actor:** Admin | **Priority:** M
- **Implementation:** `accounts/services.py:227` — `suspend_user(*, user, actor, reason)`; `accounts/services.py:307` — `reactivate_user(*, user, actor)`. Fields: `accounts/models.py:34` `is_suspended`, `:42` `suspension_reason`, `:47` `suspended_at`, `:48` `suspended_by` (self-FK, `SET_NULL`). Signal: `accounts/signals.py:47` — `on_user_suspension_state_changed` (logs `signal:user.suspended`/`signal:user.reactivated`, deliberately without actor/reason per Rule 8)
- **View:** `dashboard/views.py:387` — `UserActionView` (dispatches suspend/reactivate, `form_valid` at line 416)
- **Test evidence:**
  - Service layer: `dashboard/tests/test_admin_services.py:136` — `SuspendUserTests` (7 tests incl. Rule 10 canonical `authenticate()` check); `:208` — `ReactivateUserTests` (4 tests incl. Rule 10 inverse)
  - Signal: `dashboard/tests/test_signals.py:18` — `UserSuspensionSignalTests` (6 tests covering fire-on-suspend, fire-on-reactivate, and all 3 negative-fire cases)
  - Permissions: `dashboard/tests/test_admin_permissions.py:237` — `UserActionPermissionTests`
  - Views: `dashboard/tests/test_admin_views.py:552` — `UserActionViewTests` (suspend/reactivate/empty-reason/unknown-action/GET-405/domain-error)
- **Manual verification:** Phase 5a rich-fixture live render of suspend/reactivate action panel
- **Status:** ✅

### FR-056 — Admin manages job categories
- **Actor:** Admin | **Priority:** M
- **Implementation:** `dashboard/views.py:441` — `CategoryListView` (`get_queryset` at line 448: `.annotate(job_count=Count("jobs")).order_by("name")` — Rule 3); `dashboard/views.py:453` — `CategoryCreateView`; `dashboard/views.py:467` — `CategoryUpdateView`; `dashboard/views.py:483` — `CategoryDeleteView` (`ProtectedError` caught in `form_valid` at line 508 — Rule 13: correct constraint enforcement, not a bug). Form: `dashboard/forms.py:141` — `JobCategoryForm(BootstrapFormMixin, forms.ModelForm)`
- **Templates:** `dashboard/templates/dashboard/admin/categories_list.html`, `category_form.html`, `category_delete_confirm.html`
- **Test evidence:**
  - Permissions: `dashboard/tests/test_admin_permissions.py:270,301,332,369` — `CategoryListPermissionTests`, `CategoryCreatePermissionTests`, `CategoryUpdatePermissionTests`, `CategoryDeletePermissionTests`
  - Views: `dashboard/tests/test_admin_views.py:95` — `CategoryListQueryCountTests` (query bound + Rule 3 ordering); `:244` — `CategoryDeleteViewProtectedErrorTests`; `:275,287` — `CategoryCreateViewTests`, `CategoryUpdateViewTests`
- **Manual verification:** Phase 5a live category CRUD smoke test
- **Status:** ✅

### FR-057 — Admin configures system-wide settings
- **Status:** ⏸ DEFERRED — not urgent for viva demonstration
- **Rationale:** M7 scope focused on moderation (approvals + suspensions + category CRUD). System-wide settings is a distinct concern (site name, email backend, file size limits per `docs/02_functional_requirements.md`) that would extend M7 scope without proportional viva benefit.

## Non-Functional Requirements

### NFR-REL-03 — DB transactions on multi-step writes
- All 7 M7 service functions wrapped in `@transaction.atomic`: `accounts/services.py:107,158,226,306`; `jobs/services.py:64,109,163`.
- Test evidence: transaction-atomicity tests in `dashboard/tests/test_admin_services.py` (e.g. `ApproveEmployerTests.test_transaction_atomicity`, `SuspendUserTests` equivalent) — mock `logger.info` to raise mid-flight, confirm the DB state rolls back.
- **Status:** ✅

### NFR-SEC-05 — RBAC at view level
- All 11 M7 URLs gate on `AdminRequiredMixin` (`accounts/permissions.py:29`), composed via `LoginRequiredMixin, AdminRequiredMixin` on every M7 view class.
- Rule 9 verification: 52 paths across 11 URLs verified in `dashboard/tests/test_admin_permissions.py` — see the Rule 9 Path Coverage table below.
- **Status:** ✅

### NFR-PERF-02 — Pagination on list views
- All 4 M7 `ListView`s (`PendingEmployersListView`, `PendingJobsListView`, `UsersListView`, `CategoryListView`) set `paginate_by = 20`.
- **Status:** ✅

### NFR-PERF-03 — Indexed fields for filtered columns
- `UsersListView` filters on `role`/`is_suspended` (both plain indexed-by-default lookups on small enum-like columns); `PendingJobsListView`/`JobActionView` filter on `Job.status`, which reuses `Job.Meta.indexes` from M4 (`jobs/models.py`).
- Query counts stable under scale (Rule 6 bounds documented below) — verified by seeding 15 rows per ListView test and confirming the count doesn't change.
- **Status:** ✅

## Codified Rules Verified in M7

### Rule 1 (multiline template comments)
- Applied: `jobs/templates/jobs/job_detail.html:26-31` — `{% comment %}...{% endcomment %}` documents the `suspend_job_form` context-variable gate (admin-only, published-only).
- **Status:** ✅

### Rule 2 (reverse accessors pre-scoped in services)
- Applied: `dashboard/templates/dashboard/admin/categories_list.html:18` renders `{{ category.job_count }}` (pre-annotated in the view's `get_queryset()`), not `category.jobs.count` or `category.jobs.all|length`. Confirmed via grep across all 7 new admin templates: zero reverse-accessor patterns.
- **Status:** ✅

### Rule 3 (annotate + explicit order_by)
- Applied: `dashboard/views.py:450` — `CategoryListView.get_queryset()`: `JobCategory.objects.annotate(job_count=Count("jobs")).order_by("name")`.
- Test evidence: `dashboard/tests/test_admin_views.py::CategoryListQueryCountTests::test_category_list_ordered_after_annotate`
- **Status:** ✅

### Rule 4 (verify by consequence)
- Applied: Phase 2's `accounts/services.py` overwrite was caught by consequence — the resulting `ImportError` cascade across the whole test suite was positive evidence that 9 pre-existing call sites genuinely depended on the file's original M2/M3 content, not a false alarm to route around.
- **Status:** ✅

### Rule 5 (factory defaults avoid silent UNIQUE collisions)
- Applied: 3 self-authored test bugs caught and fixed in `dashboard/tests/test_admin_services.py` during Phase 7b-i (`ApproveJobTests.test_wrong_status_raises_error`, `SuspendJobTests.test_wrong_status_raises_error`, `SuspendJobTests.test_suspension_and_rejection_reasons_are_separate_fields`) — each fixed by passing explicit, unique `make_employer(...)` names instead of relying on implicit defaults across multiple factory calls in one test method.
- **Status:** ✅

### Rule 6 (assertNumQueries bounds)
- Applied: 4 `assertNumQueries` tests in `dashboard/tests/test_admin_views.py`, bounds 9/9/9/9, each with a documented breakdown (see Query Count Contracts table below).
- **Scope clarification codified in M7 (not a new rule, a refinement):** Rule 6 does not apply to single-object mutation services (`approve_employer`, `suspend_user`, etc.) — their query count is constant by construction, so `assertNumQueries` there would be a contrived, non-regression-catching test. No `assertNumQueries` calls exist in `test_admin_services.py`, and this is a deliberate scope boundary, not an oversight.
- **Status:** ✅

### Rule 7 (all test_func branches exercised)
- Applied: `dashboard/tests/test_admin_permissions.py` exhaustively covers every M7 URL × role combination (seeker/employer/admin/superuser-without-role/anonymous), 52 paths total.
- **Status:** ✅

### Rule 8 (honor prior-milestone seams)
- Applied: M6's `Temporary until M7` breadcrumbs in `admin_dashboard.html` (lines 47/67/106 per the M6 completion summary) were replaced with real in-app links (`dashboard:admin_pending_employers`, `dashboard:admin_pending_jobs`, `dashboard:admin_categories`) exactly as M6 flagged — see `dashboard/templates/dashboard/admin_dashboard.html:48,68,111`. The Django admin link itself was *retained*, not deleted, per the ADR below — a seam decision in the other direction (keep, don't orphan).
- **Status:** ✅

### Rule 9 (codebase security model precedence)
- Applied: every one of the 8 GET-serving M7 URLs has a `test_superuser_without_admin_role_gets_403` canonical test in `dashboard/tests/test_admin_permissions.py`, confirming `is_superuser` alone never grants access — only `role == "admin"` does, matching `AdminRequiredMixin`'s actual (sole) gate.
- **Status:** ✅

### Rule 10 (paired-flag invariants) — NEW IN M7
- **Applied:** `suspend_user` (`accounts/services.py:227`) flips `is_suspended=True` and `is_active=False` atomically; `reactivate_user` (`accounts/services.py:307`) restores both.
- **Test evidence:** `dashboard/tests/test_admin_services.py::SuspendUserTests::test_rule_10_login_blocked_after_suspend` and `ReactivateUserTests::test_rule_10_login_restored_after_reactivate`
- **Canonical:** `authenticate()` returns `None` after suspend, non-`None` after reactivate — observable behavior, not just flag-value assertions.

### Rule 11 (verify existence before Write; extends Rule 4 to file-level ops) — NEW IN M7
- **Applied:** Phase 2's `accounts/services.py` overwrite mistake (writing new content without reading the pre-existing M2/M3 file first) was recovered via the same "verify by consequence" discipline as Rule 4, applied specifically to whole-file writes. The lesson was carried forward into Phase 6: the existing `accounts/signals.py` was read and extended, not overwritten, when adding the new suspension-logging receiver.

### Rule 12 (avoid semantic overloading of fields) — NEW IN M7
- **Applied:** `User.suspension_reason` (`accounts/models.py:42`) and `Job.suspension_reason` (`jobs/models.py:90`) are dedicated fields, kept separate from `Job.rejection_reason` — symmetry across models was the signal that a second field, not a shared one, was correct.
- **Test evidence:** `dashboard/tests/test_admin_services.py::SuspendJobTests::test_suspension_and_rejection_reasons_are_separate_fields`

### Rule 13 (diagnose before fixing) — NEW IN M7
- **Applied:** Phase 3's "Engineering" category-name UNIQUE-constraint failure (correct constraint enforcement, stale dev-DB fixture data, not a form bug); `CategoryDeleteView`'s `ProtectedError` handling (`dashboard/views.py:508-520`) surfaces the constraint semantically via `messages.error()` rather than being treated as a bug to route around.
- **Test evidence:** `dashboard/tests/test_admin_views.py::CategoryDeleteViewProtectedErrorTests`

### Rule 14 (explicit template names must be the only lookup path) — NEW IN M7
- **Applied:** Phase 4a's `PendingJobsListView` silently rendered `jobs/job_list.html` (Django's implicit fallback) before `dashboard/admin/pending_jobs.html` existed — caught before Phase 5a shipped, and that template was built first as the phase's opening item specifically to close the gap.
- **Test evidence:** `dashboard/tests/test_admin_views.py::Rule14TemplateResolutionTests` — 8 tests, one per M7 view (4 ListViews, `UserDetailView`, 3 Category CRUD views), each asserting `response.templates[0].name` equals the explicit template and (for `pending_jobs`) that the fallback name is absent.

### Rule 15 (phase summaries as delivery receipts) — NEW IN M7
- **Applied:** Phase 4b's `STATUS_COLOR` gap (Phase 2's plan claimed the dict was already extended for `Job.Status`; it factually had zero such entries — caught by live rendering showing "secondary" instead of "danger"); Phase 6's TODO-format contradiction (draft claimed `applications/signals.py`'s colon-dash convention applied; the actual file uses a parenthetical `# TODO(M8): ...` format).
- **Discipline propagated:** every phase's audit step re-verified claims from prior phases (and this session's own draft text) against the actual codebase, not against summaries.

### Rule 16 (fixture-shape coverage vs. code-path coverage) — NEW IN M7
- **Applied:** Phase 5a's `VariableDoesNotExist` crash on `user_detail.html`'s `{{ target_user.suspended_by.get_full_name|default:... }}` when `suspended_by` was `None` — Django's `default` filter resolves its argument strictly, before `default` can catch the exception.
- **Test evidence:** `dashboard/tests/test_admin_views.py::UserDetailViewRule16Tests` — both `test_populated_state_renders_suspended_by_name` and `test_empty_state_renders_placeholder_without_crash`.

### Rule 17 (fixture cleanup discipline against script crashes) — NEW IN M7
- **Applied:** Phase 5b's orphaned `suspseeker_b64d29` fixture, left behind when a Phase 5a shell smoke-test script crashed mid-run and its trailing (non-`finally`) cleanup line never executed, silently polluting a later verification run.
- **Discipline:** all M7 shell smoke tests use `try`/`finally` cleanup blocks; all `TestCase`-based tests rely on Django's automatic per-method transaction rollback instead.

### Rule 18 (Django-version-aware API assumptions) — NEW IN M7
- **Applied:** Phase 6's `Signal._live_receivers(sender=...)` discovery — Django 5.2 returns a `(sync_receivers, async_receivers)` tuple, not a flat list; an initial smoke-test script that treated it as a flat list produced a coincidentally-plausible count that was actually the tuple length.
- **Discipline:** any Django internal API used in a smoke-test script is verified against the actual installed Django version (5.2.15 in this project) before trusting its shape.

## Coverage Summary

| App/File | Coverage | Notes |
|---|---|---|
| `accounts/services.py` | 100% | M7 additions + pre-existing M2/M3 code |
| `accounts/signals.py` | 100% | M7 receiver + pre-existing M2/M3 receiver |
| `accounts/exceptions.py` | 100% | M7 new file |
| `accounts/models.py` | 91% | 7 missing lines are all pre-existing M2/M3 `__str__` methods (`User`, `JobSeekerProfile`, `EmployerProfile`, `Education`, `Experience`, `Skill`, `Resume`) never exercised by any test in the whole suite — pre-existing gap, not an M7 regression |
| `dashboard/services.py` | 100% | M6 baseline + M7 Phase 5b swap |
| `dashboard/views.py` | 100% | After Phase 7b-ii coverage-gap-analysis push (94% → 100%) |
| `jobs/services.py` | 98% | Line 40 = `get_application_count`, a pre-existing M4/M5 helper outside M7 scope |
| `jobs/exceptions.py` | 100% | M7 new file |
| `dashboard/forms.py` | 95% | 2 missing lines: `_validate_reason`'s `not value` branch (never hit — forms always submit at least an empty string, never `None`) and `JobCategoryForm.clean_name`'s whitespace-only-name branch (untested; `CharField(required=True)` blocks a truly empty submission before `clean_name` runs, so only a whitespace-only name would reach this line, and no such case was tested) |

## Test Suite Summary

| Metric | Before M7 | After M7 | Delta |
|---|---|---|---|
| Total tests | 192 | 332 | +140 |
| Runtime | ~110s | ~180-185s | +~70-75s |
| `dashboard/views.py` coverage | 100% (M6) | 100% | maintained after +M7 code |
| M7-specific code coverage (services/signals/exceptions) | N/A | 98-100% | new |
| flake8 status | clean | clean (100-char width — see Deferred Work) | — |
| Codified rules | 9 (M5+M6) | 18 (M5+M6+M7) | +9 |

## Query Count Contracts Documented

| ListView | Bound | Breakdown |
|---|---|---|
| `PendingEmployersListView` | 9 | session load + auth user load + `admin_workload_context`'s 2 counts (runs on every admin page) + pagination `count()` + select_related list query (user, company) + 3-query session-save trio (SAVEPOINT/UPDATE/RELEASE) |
| `PendingJobsListView` | 9 | same shape |
| `UsersListView` | 9 | same shape; stable with and without `?role=&suspended=&q=` filters applied |
| `CategoryListView` | 9 | `annotate(job_count=Count("jobs"))` folds the per-category count into the single list query (no N+1) |

## Rule 9 Path Coverage

| URL Group | URLs | States per URL | Paths |
|---|---|---|---|
| GET-serving M7 URLs | 8 | 5 (seeker/employer/admin/superuser-no-role/anonymous) | 40 |
| POST-only action URLs | 3 | 4 (GET-405/admin-valid-POST/non-admin-POST/anonymous-POST) | 12 |
| **Total** | **11** | | **52** |

## Deferred to Future Milestones

- **FR-057 (system-wide settings)** — deferred; not urgent for viva.
- **AuditLog / ActivityLog writes** — M8 scope; `TODO(M8)` stubs in both `accounts/services.py` and `jobs/services.py`.
- **Notifications on admin actions** — M8 scope; `TODO(M8)` stubs in the same service files plus `accounts/signals.py`.
- **Bulk actions (approve/reject multiple at once)** — M8/M9 scope.
- **`accounts/services.py` at 366 lines** — M9 refactoring candidate; documented via the file's own module docstring.
- **`my_jobs.html` status filtering for SUSPENDED** — M8 UX enhancement (Phase 5b decision to make the `suspended_jobs` stat tile non-clickable rather than build a filtered list view prematurely).
- **Explicit 100-char line-length convention codification** — M9 candidate (`setup.cfg` / `pyproject.toml`); the convention has been empirically consistent across 6 milestones of code but was never written down.
- **Isolated test-DB smoke-test infrastructure** — M9 candidate; current shell smoke tests rely on Rule 17's `try`/`finally` discipline rather than a dedicated throwaway test database.

## Sign-Off

Verified against:
- `docs/02_functional_requirements.md` (FR-052 through FR-057)
- `docs/03_non_functional_requirements.md`
- `docs/07_architecture.md` (thin views, fat services, transaction atomicity)
- `docs/08_database_design.md` (User field additions, Job field additions)
- `docs/milestones/M5_completion_summary.md` (Rules 1–7 inherited)
- `docs/milestones/M6_completion_summary.md` (Rules 8–9 inherited)

Ready for M8 (Advanced Modules — Notifications, Saved Jobs, Chart.js analytics, Activity/Audit logs, Reporting).
