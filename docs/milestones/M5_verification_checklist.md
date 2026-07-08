# M5 — Application + Resume Module — Verification Checklist

**Milestone:** M5
**Date completed:** 2026-07-05
**Total FRs addressed:** 6 (FR-030 through FR-035) + FR-040 (resume download by employer)
**Total NFRs touched:** NFR-REL-03, NFR-SEC-05, NFR-PERF-02, NFR-PERF-03

## Functional Requirements

### FR-030 — One-click apply using profile + resume
- **Actor:** Job Seeker | **Priority:** M
- **Implementation:** `applications/services.py:28` — `submit_application()` (decorated `@transaction.atomic` at line 27), snapshots the seeker's active resume and creates the `Application` row.
- **View entry point:** `applications/views.py:20` — `ApplyToJobView(LoginRequiredMixin, JobSeekerRequiredMixin, FormView)`; `form_valid()` at line 44 calls the service.
- **UI entry point:** `jobs/templates/jobs/job_detail.html:52` — the "Apply now" button, gated by `jobs/views.py:89-115` (`JobDetailView.get_context_data()`, which computes `already_applied`/`has_active_resume`/`job_is_closed`).
- **Test evidence:**
  - `applications/tests/test_services.py:32` — `SubmitApplicationTests.test_happy_path_creates_application`
  - `applications/tests/test_views.py:25` — `ApplyToJobViewTests.test_post_creates_application_and_redirects`
  - `applications/tests/test_views.py:18` — `ApplyToJobViewTests.test_get_renders_confirm_page`
- **Manual verification:** Phase 4b live-server smoke test — registered/verified employer + job seeker, full curl round-trip (apply → 200 confirm page → POST → 302 redirect → 200 detail page showing "Submitted").
- **Status:** ✅

### FR-031 — Prevent duplicate applications
- **Actor:** Job Seeker | **Priority:** M
- **Implementation:**
  - DB level: `applications/models.py:32` — `unique_together = [("job", "job_seeker")]`
  - Service level (defensive, checked before the DB would reject): `applications/services.py:57-59` inside `submit_application()`, raising `DuplicateApplicationError`
- **Test evidence:**
  - `applications/tests/test_models.py:38` — `ApplicationModelTests.test_unique_together_prevents_duplicate_at_db_level` (raw `IntegrityError`)
  - `applications/tests/test_services.py:43` — `SubmitApplicationTests.test_duplicate_raises_error` (service-level `DuplicateApplicationError`)
- **Manual verification:** Phase 4b — `apply_confirm.html` shows "You've already applied to this job" with a link to the existing application when re-visiting the apply page.
- **Status:** ✅ (both DB constraint and service check verified)

### FR-032 — Job seeker tracks status
- **Actor:** Job Seeker | **Priority:** M
- **Implementation:**
  - `applications/views.py:58` — `MyApplicationsListView(LoginRequiredMixin, JobSeekerRequiredMixin, ListView)`, status filter at `applications/views.py:72-74`
  - `applications/views.py:87` — `ApplicationDetailView(IsApplicationOwnerMixin, DetailView)` shows full status + interview info
  - `applications/models.py:9` — `Application.Status` choices (submitted/under_review/shortlisted/rejected/hired)
- **UI:** `applications/templates/applications/my_applications.html`, `applications/templates/applications/application_detail.html`
- **Test evidence:**
  - `applications/tests/test_views.py:57` — `MyApplicationsListViewTests.test_only_own_applications_shown`
  - `applications/tests/test_views.py:67` — `MyApplicationsListViewTests.test_status_filter_narrows_results`
  - `applications/tests/test_models.py:33` — `ApplicationModelTests.test_default_status_is_submitted`
- **Manual verification:** Phase 4b live test — seeker's `/applications/mine/` and `/applications/<pk>/` pages confirmed showing "Submitted" then later "Shortlisted" after employer action, plus interview details once scheduled.
- **Status:** ✅

### FR-033 — Employer views, filters, sorts applicants
- **Actor:** Employer | **Priority:** M
- **Implementation:** `applications/views.py:100` — `JobApplicantsListView(LoginRequiredMixin, EmployerRequiredMixin, ListView)`; ownership check in `dispatch()` at lines 106-113; status filter at 124-126; whitelisted sort at 127-130 (`{"-applied_at", "applied_at", "status"}` — prevents arbitrary `ORDER BY` injection).
- **UI:** `applications/templates/applications/job_applicants.html`
- **Test evidence:**
  - `applications/tests/test_views.py:127` — `JobApplicantsListViewTests.test_employer_sees_applicants_for_own_job_only`
  - `applications/tests/test_views.py:135` — `JobApplicantsListViewTests.test_sort_whitelist_rejects_arbitrary_input`
  - `applications/tests/test_views.py:144` — `JobApplicantsListViewTests.test_status_filter_works`
- **Manual verification:** Phase 4b — logged in as employer, `/applications/manage/job/backend-developer/` showed "1 applicant" with correct status badge.
- **Status:** ✅

### FR-034 — Employer shortlist/reject
- **Actor:** Employer | **Priority:** M
- **Implementation:**
  - `applications/services.py:80-97` — `ALLOWED_TRANSITIONS` state machine; `applications/services.py:100` — `change_application_status()` (`@transaction.atomic` at line 99)
  - `applications/forms.py:29` — `ApplicationStatusForm` dynamically restricts the dropdown to legal next states only (built from `ALLOWED_TRANSITIONS` in `__init__`)
  - `applications/views.py:170` — `UpdateApplicationStatusView(IsApplicationJobOwnerMixin, FormView)`, `http_method_names = ["post"]` at line 175
- **Test evidence:**
  - `applications/tests/test_services.py:99` — `ChangeApplicationStatusTests.test_valid_transitions_succeed` (every allowed pair)
  - `applications/tests/test_services.py:114` — `ChangeApplicationStatusTests.test_invalid_transitions_raise_error` (terminal states)
  - `applications/tests/test_views.py:197` — `UpdateApplicationStatusViewTests.test_post_valid_transition_succeeds`
  - `applications/tests/test_views.py:217` — `UpdateApplicationStatusViewTests.test_get_returns_405`
- **Manual verification:** Phase 4b — shortlisted the live test applicant via curl POST, dropdown confirmed showing only `under_review`/`shortlisted`/`rejected` (not `hired`) from the `submitted` state.
- **Status:** ✅ (notification on status change is `TODO(M8)` — stub only, by design; see Deferred section)

### FR-035 — Employer schedules interview for shortlisted candidate
- **Actor:** Employer | **Priority:** S
- **Implementation:**
  - `applications/services.py:143` — `schedule_interview()` (`@transaction.atomic` at line 142), guarded by `application.status != SHORTLISTED` check raising `InterviewNotAllowedError`
  - `applications/permissions.py:38` — `CanScheduleInterviewMixin(IsApplicationJobOwnerMixin)`, `test_func()` at line 42 checks `SHORTLISTED`
  - `applications/views.py:214` — `ScheduleInterviewView(CanScheduleInterviewMixin, FormView)`
  - `applications/models.py:62` — `Interview` model with `validate_future_datetime` validator (`applications/validators.py`)
- **Test evidence:**
  - `applications/tests/test_services.py:147` — `ScheduleInterviewTests.test_happy_path_creates_interview`
  - `applications/tests/test_services.py:162` — `ScheduleInterviewTests.test_non_shortlisted_raises_error`
  - `applications/tests/test_permissions.py:93` — `InterviewSchedulingPermissionTests.test_shortlisted_application_allows_scheduling`
  - `applications/tests/test_permissions.py:100` — `InterviewSchedulingPermissionTests.test_non_shortlisted_returns_403`
- **Manual verification:** Phase 4b — scheduled a real interview (remote, future datetime) via curl; confirmed it appeared on both the employer's applicant detail page and the seeker's application detail page.
- **Status:** ✅

### FR-040 — Employer downloads applicant's resume
- **Actor:** Employer | **Priority:** M
- **Implementation:** `applications/templates/applications/applicant_detail.html:90-91` — "Download resume" button linking to `application.resume.file.url`; the `resume` FK on `Application` (`applications/models.py`, `on_delete=PROTECT`) guarantees the exact submitted version is always resolvable, even if the seeker later replaces their active resume.
- **Test evidence:** `applications/tests/test_views.py:174` — `ApplicantDetailViewTests.test_renders_full_profile` (asserts 200 + seeker identity visible; does not assert the literal download byte stream, which is Django's `FileField.url` machinery, not application logic).
- **Manual verification:** Phase 4b — employer's applicant detail page confirmed showing a working resume link during the live curl session.
- **Status:** ✅

## Non-Functional Requirements

### NFR-REL-03 — DB transactions on multi-step writes
- **Evidence:** `@transaction.atomic` on all three service functions: `applications/services.py:27` (`submit_application`), `:99` (`change_application_status`), `:142` (`schedule_interview`).
- **Test evidence:** `applications/tests/test_services.py:84` — `SubmitApplicationTests.test_transaction_atomicity` (forces a `RuntimeError` mid-transaction via `unittest.mock.patch`, asserts zero rows persist).
- **Status:** ✅

### NFR-SEC-05 — RBAC at view level, not template hiding
- **Evidence:** `applications/permissions.py` — all three mixins (`IsApplicationOwnerMixin` line 6, `IsApplicationJobOwnerMixin` line 22, `CanScheduleInterviewMixin` line 38), each composed into the relevant view's class bases (not conditionally rendered template links).
- **Test evidence:** `applications/tests/test_permissions.py` — 12 tests covering wrong-role (authenticated, wrong `role`) and wrong-owner (authenticated, correct role, wrong object) cases across all three mixins, including the Phase 7 gap-fix `test_seeker_cannot_access_applicant_detail_url` (line 66).
- **Manual verification:** Phase 4b — confirmed live 403s for: employer on `/applications/mine/`, seeker on `/applications/manage/job/<slug>/`, seeker on employer's `/applications/manage/<pk>/`.
- **Status:** ✅

### NFR-PERF-02 — Pagination on list views
- **Evidence:** `paginate_by = 20` on `MyApplicationsListView` (`applications/views.py:64`) and `JobApplicantsListView` (`applications/views.py:105`).
- **Test evidence:** `applications/tests/test_views.py:111` — `MyApplicationsListViewTests.test_pagination` (21 applications → 2 pages).
- **Status:** ✅

### NFR-PERF-03 — Indexed fields for frequently filtered columns
- **Evidence:** `applications/models.py:34-37` — `Application.Meta.indexes` on `status`, `applied_at`, and the composite `(job, status)` used by employer applicant filtering.
- **Query verification:** `assertNumQueries` bound held stable at **9** queries regardless of row count (10 vs 21 applications) in both `MyApplicationsListViewTests.test_query_count_bounded` (`applications/tests/test_views.py:92`) and `JobApplicantsListViewTests.test_query_count_bounded` (`applications/tests/test_views.py:155`) — confirms no N+1 regression as data grows (Rule 6).
- **Status:** ✅

## Coverage Summary

| App | Coverage | Notes |
|---|---|---|
| applications/ | 99% | All non-trivial paths tested. Remaining gap = `forms.py` (94%, 2 lines) and `views.py` (96%, 5 lines) — both are defensive exception handlers for race conditions unreachable through the normal form/view flow (see M5 completion summary §3 for detail); `permissions.py` closed to 100% in Phase 6/7 after a coverage-driven gap was found and fixed |
| accounts/ | 91% (models), 81% (views), 94% (forms) | No regression from M5 — identical to pre-M5 baseline |
| jobs/ | 95-100% across files | `jobs/services.py` (new in M5) at 86% — `get_applicant_count()` (single-object helper) not exercised directly by tests, only its list-annotating sibling `annotate_applicant_counts()` is |
| companies/ | 97-100% | No regression |
| core/ | 92-100% | No regression |

## Test Suite Summary

| Metric | Before M5 | After M5 | Delta |
|---|---|---|---|
| Total tests | 48 | 114 | +66 |
| Runtime | ~15-20s | ~67-72s | +~50s (expected — 66 new DB-backed tests) |
| flake8 status | clean | clean | — |

## Deferred to Future Milestones

- **Notifications** (email + in-app) — `TODO(M8)` stubs in `applications/services.py` (status-change, interview-scheduled) and `applications/signals.py` (application-created, interview-created).
- **ActivityLog / AuditLog writes** — `TODO(M8)` stubs in the same files; the design-note docstring at the top of `applications/signals.py` explains why these belong in services (actor-scoped) rather than signals (no request context).
- **SavedJob** — scoped to M8 per `docs/05_mvp_scope.md`; not touched in M5.
- **In-app admin approval UI** — scoped to M7; employer approval and job publish-approval were done via Django admin directly throughout M4/M5 as a stand-in.

## Sign-Off

Verified against:
- `docs/02_functional_requirements.md`
- `docs/03_non_functional_requirements.md`
- `docs/07_architecture.md` (thin views, fat services, model-free dashboard)
- `docs/08_database_design.md` (Application, Interview, on_delete strategy)

Ready for M6 (Dashboards MVP).
