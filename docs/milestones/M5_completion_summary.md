# M5 — Application + Resume Module — Completion Summary

**Milestone:** M5 (Application + Resume Modules)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 7 (this document), single continuous session, 2026-07-05
**Framework:** Django 5.2 (LTS), PostgreSQL-ready (SQLite dev)

---

## 1. What Was Built

M5 adds the application pipeline that connects job seekers to the jobs built in M4: a job seeker can apply to a published job with one click (using their existing profile and active resume), track their application through a fixed set of statuses (submitted → under review → shortlisted → hired, or rejected at any non-terminal point), and an employer can review applicants for their own jobs, filter and sort them, move an application through that status pipeline, and schedule an interview once a candidate is shortlisted. The module enforces three business-critical constraints throughout: a seeker cannot apply to the same job twice (enforced at both the database and service layer), the exact resume version submitted with an application is permanently preserved even if the seeker later uploads a new one, and status changes can only follow a fixed set of legal transitions — a rejected or hired application can never be moved again, and an interview can only be scheduled once an application has been shortlisted.

## 2. Architecture Decisions

### Decision: FormView (not CreateView) when the service layer owns object creation
- **Context:** `ApplyToJobView` and `ScheduleInterviewView` both need to create a model instance, but the actual creation logic lives in `applications/services.py` (validation, resume snapshotting, transactions), not in a bare `form.save()`.
- **Options considered:** (1) `CreateView`, overriding `form_valid()` to bypass `form.save()` and call the service instead; (2) plain `FormView`, since the form here is really just an input-validation surface, not a model-binding surface.
- **Choice:** `FormView` for both.
- **Rationale:** `CreateView` promises "this form maps directly to a model save," which becomes misleading once the actual save is delegated elsewhere with extra validation and side effects. `FormView` makes that delegation explicit and doesn't fight Django's generic-view assumptions.
- **Consequence / trade-off:** `FormView` provides no `get_object()`, so any permission mixin relying on it needed an explicit `_get_application()` override (see Decision 8). This is a real cost paid once per view, not a recurring one.

### Decision: Absolute imports throughout (never relative)
- **Context:** A draft example in the Phase 2 instructions used `from .models import Application`.
- **Options considered:** relative imports (as drafted) vs. absolute imports (`from applications.models import ...`), matching the rest of the codebase.
- **Choice:** Absolute imports everywhere in `applications/`.
- **Rationale:** `accounts/`, `jobs/`, and `companies/` use absolute imports exclusively; introducing relative imports in one app would make that one app read differently from every other for no functional benefit.
- **Consequence / trade-off:** None — purely a consistency win, confirmed and carried forward explicitly in Phase 2 approval.

### Decision: Resume standalone `ModelAdmin` left off; `resume` dropped from `ApplicationAdmin.autocomplete_fields`
- **Context:** `ApplicationAdmin` was specified with `autocomplete_fields = ("job", "job_seeker", "resume")`, but `accounts.Resume` is only registered as a `TabularInline` under `JobSeekerProfileAdmin`, not as its own `ModelAdmin` — a hard requirement for Django's `autocomplete_fields`.
- **Options considered:** (1) register `Resume` as a standalone `ModelAdmin` to satisfy the requirement; (2) drop `resume` from `autocomplete_fields`, keep `job`/`job_seeker`.
- **Choice:** (2) — dropped `resume`, left a comment explaining why.
- **Rationale:** Resume is deliberately *owned data* in the M3 design (an employer or admin browsing a standalone resume list bypasses the single-active-resume invariant the profile UI enforces); registering it standalone for a Phase 1 admin convenience would create a UX path that undermines an M3 business rule. This was surfaced to the user and explicitly confirmed as the right call, not a silent workaround.
- **Consequence / trade-off:** Admins select a resume via a plain dropdown in `ApplicationAdmin` instead of an autocomplete widget — negligible cost, since resumes are rarely edited from the admin panel directly.

### Decision: Application URLs are PK-based, not slug-based
- **Context:** Every other public-facing model in the project (`Job`, `Company`, `JobCategory`) uses slug-based URLs.
- **Options considered:** slugs (for consistency) vs. primary keys.
- **Choice:** Primary keys (`/applications/<int:pk>/`, `/applications/manage/<int:pk>/`).
- **Rationale:** An `Application` has no natural public identity or SEO value — it's a private join between one job and one seeker, never linked from outside the authenticated app. A slug would need to be synthesized from data that isn't unique per se (job title + seeker name) for no benefit.
- **Consequence / trade-off:** URLs are less human-readable, but that's the correct trade for a private, non-discoverable resource.

### Decision: Signals vs. Services split for side effects
- **Context:** `Application`/`Interview` state changes need to eventually trigger notifications (M8) and activity/audit logging (M8), but M5 only stubs these.
- **Options considered:** (1) put all side-effect logic in `post_save` signals; (2) put actor-dependent logic in services, use signals only for actor-independent logging/notification stubs.
- **Choice:** Split — `applications/signals.py` handles logging-only stubs (create + status-change events), `applications/services.py` carries the `TODO(M8)` markers for audit-trail writes that need the acting user.
- **Rationale:** Django signals receive the model instance but never the request or the acting user — they cannot know *who* made a change, only *that* it changed. Audit trails (M8 FR-075/076) require actor + before/after state, which only the service function (which already takes `actor` as an explicit keyword argument) can provide. This is documented as a standing design note at the top of `signals.py` specifically so the M8 implementer doesn't default to "just add it to the signal handler."
- **Consequence / trade-off:** Two integration points for M8 instead of one, but each is the *correct* one for its kind of side effect — a smaller true cost than debugging a signal handler that silently can't know who acted.

### Decision: Two service functions for applicant counts
- **Context:** The employer's job list needs an "Applicants (N)" figure per job.
- **Options considered:** (1) one function only, called once per row (simple, but N+1 on a list of jobs); (2) one function only, an annotated-queryset version, used everywhere; (3) both — a single-object helper for detail-page use, and a queryset annotator for list-page use.
- **Choice:** (3) — `get_applicant_count(*, job)` and `annotate_applicant_counts(*, queryset)`, both in `jobs/services.py`.
- **Rationale:** The single-job helper is the right shape for a one-off detail-page count where a single extra query is irrelevant; the queryset annotator is required for a list view where calling the single-object helper per row would reintroduce exactly the kind of N+1 this project has been careful to avoid elsewhere (M4's job search, M3's profile pages).
- **Consequence / trade-off:** Two functions to maintain instead of one, but each is genuinely used for a distinct access pattern — not speculative duplication.

### Decision: `applicant_detail.html` accepted at 131 lines (over the ~120 budget)
- **Context:** Phase 4b's template-size convention capped individual templates at ~120 lines; this one landed at 131.
- **Options considered:** (1) split the five profile sub-cards (personal/skills/education/experience/certificates) into a separate `_applicant_profile.html` partial; (2) accept the overage.
- **Choice:** (2) — accepted as-is (flagged via `AskUserQuestion`, no response within the timeout, proceeded with the recommended option).
- **Rationale:** This page is the single most content-dense view in the module by design — an employer needs the full candidate picture (profile + cover letter + resume + status control + interview control) in one place to make a hiring decision without navigating away. Splitting it into a partial would fragment one logical review screen for the sake of a line-count target, not for any real maintainability gain.
- **Consequence / trade-off:** One template slightly exceeds house style; acceptable because the alternative actively hurts the reviewing experience it exists to support.

### Decision: `_get_application()` hook method on ownership mixins
- **Context:** `IsApplicationOwnerMixin`/`IsApplicationJobOwnerMixin`/`CanScheduleInterviewMixin` need the `Application` instance inside `test_func()`, but `FormView`-based views (unlike `DetailView`) don't provide `get_object()`.
- **Options considered:** (1) require every consuming view to be a `DetailView`; (2) define a `_get_application()` method on the mixin (defaulting to `self.get_object()`) that `FormView` subclasses can override.
- **Choice:** (2).
- **Rationale:** This keeps the mixins usable across both view shapes without duplicating the ownership-check logic. It was explicitly flagged as a "mandatory override" requirement during Phase 3/4 planning specifically because this exact `AttributeError` class of bug (missing `get_queryset()`/`get_object()` on a plain view) had already been hit once in M4's `JobOwnerMixin`.
- **Consequence / trade-off:** Every `FormView`-based consumer must remember the override, or the mixin silently breaks with an `AttributeError` at request time rather than at import time. Mitigated by the explicit flag and consistent pattern across `UpdateApplicationStatusView` and `ScheduleInterviewView`.

### Decision: Dynamic status-form choices (state machine restriction in the form itself)
- **Context:** `ApplicationStatusForm`'s `new_status` field needs to reject illegal transitions.
- **Options considered:** (1) render all five statuses as choices, reject illegal ones only in `clean_new_status()`; (2) build the choice list dynamically from `ALLOWED_TRANSITIONS[current_status]` in `__init__`, so illegal options never appear in the rendered `<select>` at all.
- **Choice:** (2), with `clean_new_status()` kept as a defensive second check.
- **Rationale:** Showing "Hired" as a selectable option when an application is still `submitted` is confusing UX and an unnecessary invitation to hit the state machine's exception path; restricting the choices at render time makes the legal-transition constraint visible to the user, not just enforced silently on the server.
- **Consequence / trade-off:** The `clean_new_status()` defensive branch is now effectively unreachable through the live form (Django's `ChoiceField` rejects out-of-choice values before the custom `clean_` method ever runs), which shows up as a small, accepted coverage gap (see §3).

### Decision: `http_method_names = ["post"]` on `UpdateApplicationStatusView`
- **Context:** There's no reason for this view to render anything on `GET` — the status-change form lives embedded in `applicant_detail.html`, not on its own page.
- **Options considered:** (1) support `GET` too, rendering a redundant standalone form page; (2) restrict to `POST` only, returning Django's built-in `405 Method Not Allowed` for anything else.
- **Choice:** (2).
- **Rationale:** A view that only ever receives `POST`s from one page shouldn't pretend to have a `GET` page — keeping `http_method_names` minimal makes the view's actual contract explicit and machine-checkable (a test asserts the 405).
- **Consequence / trade-off:** None of note — a strictly clearer contract at zero cost.

## 3. Bugs Caught (and Why That Matters)

### Bug: `{# ... #}` multiline comment → infinite recursion
- **How discovered:** Live server testing in Phase 4b — every page rendering a status badge returned `500 RecursionError`.
- **Root cause:** Django's `{# ... #}` comment tag only scans a single line for the closing `#}`; a 3-line `{# ... #}` block in `_status_badge.html` that documented example usage (including a literal `{% include "applications/_status_badge.html" ... %}` string) leaked that example text out of the comment's actual scope on line 2, where it got parsed as a **real** self-referencing `{% include %}` tag — every render of the badge re-triggered another render of itself.
- **Fix:** Switched to `{% comment %}...{% endcomment %}`, which properly spans multiple lines and is immune to this class of bug.
- **Lesson:** Codified as **Rule 1** — never use `{# ... #}` for a multi-line comment in any template in this project, regardless of how well-intentioned the documentation inside it is.

### Bug: `job.applications.first.pk` reverse-accessor scoping
- **How discovered:** Self-caught during Phase 4b template review, before it reached a user — noticed that `job.applications` is the reverse accessor from the *job* side, returning applications from **any** seeker, not just the one currently viewing the page.
- **Root cause:** Using an unscoped reverse accessor (`job.applications.first()`) inside a template to link "your" existing application, when the correct application had to be filtered by the specific logged-in seeker, not just any application on that job.
- **Fix:** Added `existing_application` to `ApplyToJobView.get_context_data()`, pre-filtered by both `job` and the current seeker, and passed it explicitly into the template instead of letting the template reach for an unscoped reverse accessor.
- **Lesson:** Codified as **Rule 2** — reverse accessors in templates (`foo.bar_set.all`, `obj.things.first`) are forbidden unless genuinely unscoped by nature; anything that needs to be scoped to "the current X" must be pre-filtered in the view and passed as explicit context.

### Bug: `annotate(Count(...))` → GROUP BY → non-deterministic pagination
- **How discovered:** `UnorderedObjectListWarning` surfaced in Phase 5's test run after wiring `annotate_applicant_counts()` into `EmployerJobListView`.
- **Root cause:** Django's `queryset.ordered` property returns `False` once an `annotate()` call introduces an implicit `GROUP BY`, regardless of the model's `Meta.ordering` — meaning `Job.Meta.ordering = ["-created_at"]` silently stopped applying, and paginated results could vary between requests.
- **Fix:** Chained an explicit `.order_by("-created_at")` onto the queryset after annotating, in the view itself.
- **Lesson:** Codified as **Rule 3** — any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit `.order_by(...)`; `Meta.ordering` does not survive a `GROUP BY`.

### Bug: Factory fixture UNIQUE-constraint collision
- **How discovered:** Repeatedly, while writing Phase 6 tests — `IntegrityError: UNIQUE constraint failed: accounts_user.username` on six separate occasions across all four new test files.
- **Root cause:** The `applications/tests/factories.py` helpers (`make_job()`, `make_application()`) fall back to creating a **default-named** employer/seeker (`"employer1"`, `"seeker1"`) when not given one explicitly. Any test method that called these helpers more than once — directly, or transitively through a loop or a `setUp()` + test-body combination — without passing explicit unique names collided on the default username.
- **Fix:** Each collision fixed by sharing one explicit `job`/`employer` object across the calls in a given test method instead of relying on repeated factory defaults.
- **Lesson:** Codified as **Rule 5** — any hand-rolled fixture factory must either require explicit unique-field arguments or generate a unique suffix per call; a silent default-name collision is debt, not a one-off test annoyance, since it will recur every time a new test reuses the same helper more than once per method.

### Bug: `assertNumQueries` miscalibrated bounds
- **How discovered:** Both new N+1 regression-guard tests failed immediately on first run — estimated 6 queries, actual was 9.
- **Root cause:** The estimate didn't account for framework-level overhead present on every authenticated Django test-client request: session load, auth user lookup, and — specifically for the `Client.login()`/`force_login()` path — a session-touch `SAVEPOINT`/`UPDATE`/`RELEASE SAVEPOINT` triggered on every request, not just the first.
- **Fix:** Corrected both bounds to the real observed count (9), with a comment breaking down exactly what composes that number, and confirmed the count is **stable** across 10 vs. 21 rows of underlying data (the property that actually matters for an N+1 guard).
- **Lesson:** Codified as **Rule 6** — `assertNumQueries` bounds must assert *stability under scale*, not a literal count guessed in advance; every bound must be accompanied by a comment breaking down its composition so a future reader can tell a real regression from a framework-overhead shift.

### Bug: Uncovered branch in `IsApplicationJobOwnerMixin.test_func()`
- **How discovered:** The Phase 6 coverage report, not manual testing — `applications/permissions.py` showed 96% (1 line missed: the `super().test_func()` failure branch at line 30).
- **Root cause:** Existing permission tests covered wrong-*employer* access to `applicant_detail`/`update_status`/`schedule_interview` (right role, wrong owner) and wrong-*role* access to the **list** view (`job_applicants`, which uses a manual `dispatch()` guard, not this mixin) — but no test exercised a job seeker (wrong role) hitting the **single-object** employer URLs directly, which is the one path that actually exercises this mixin's own role check rather than its ownership check.
- **Fix:** Added `test_seeker_cannot_access_applicant_detail_url` in Phase 7, closing `permissions.py` to 100%.
- **Lesson:** Codified as **Rule 7** — every branch in every `test_func()` must be exercised by a test; a coverage gap in a permission-mixin's own logic (as opposed to a defensive exception handler elsewhere) is treated as a P0 finding, not a nice-to-have.

### Not a bug — a behavior confirmed by consequence: CASCADE/PROTECT interaction
During Phase 5's N+1-verification cleanup, deleting the seeded test `User` rows directly raised `ProtectedError` (`Resume.applications` is `PROTECT`), because `JobSeekerProfile`/`Resume` cascade from `User` but `Application.resume` blocks cascading through a submitted resume. The fixtures had to be deleted in the order `Job` (cascades to `Application`) → `User` (now safe) to succeed. This wasn't a bug to fix — it was the `on_delete=PROTECT` design from `docs/08_database_design.md` working exactly as specified, confirmed by the fact that the "wrong" deletion order visibly failed.

## 4. Codified Project Rules (from M5)

- **Rule 1:** `{% comment %}...{% endcomment %}` only — never `{# ... #}` for a multi-line comment in any Django template in this project.
- **Rule 2:** Reverse accessors in templates (`foo.bar_set.all`, `obj.things.first`) are forbidden unless genuinely unscoped; anything needing "the current X" must be pre-filtered in the view and passed as explicit context.
- **Rule 3:** Any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit `.order_by(...)` — `Meta.ordering` does not survive a `GROUP BY`.
- **Rule 4:** Verify by consequence — when a fixture cleanup (or any operation) requires a specific order to succeed, that's positive evidence the underlying FK constraints are actually live, worth calling out explicitly rather than treated as incidental friction.
- **Rule 5:** Factory defaults must avoid silent UNIQUE collisions — any hand-rolled fixture factory must take explicit unique-field arguments or generate a unique suffix per call.
- **Rule 6:** `assertNumQueries` bounds assert stability-under-scale, not a literal guessed count — every bound needs a comment breaking down what composes the number.
- **Rule 7:** Every branch in every `test_func()` must be exercised by a test — coverage gaps in permission-mixin logic are P0, not nice-to-have.

## 5. Metrics Delta

| Metric | Before M5 | After M5 | Delta |
|---|---|---|---|
| Total tests | 48 | 114 | +66 |
| `applications/` line count (excl. migrations/tests) | 0 | ~640 (models 96, services 182, views 249, permissions 49, forms 89, admin 25, signals 116, exceptions 30, validators 6, urls 20, templatetags 22) | +~640 |
| `applications/` test line count | 0 | ~640 (factories 84, test_models 156, test_services 194, test_permissions 121, test_views 322) | +~640 |
| `applications/` coverage | — | 99% | — |
| `jobs/services.py` (new file) coverage | — | 86% | — |
| Full-suite runtime | ~15-20s | ~67-72s | +~50s |
| flake8 status | clean | clean | unchanged |
| Templates added | — | 6 pages + 1 partial (`_status_badge.html`) | +7 |

## 6. FR/NFR Traceability Matrix

| FR/NFR | Requirement | Implementation | Test |
|---|---|---|---|
| FR-030 | One-click apply using profile + resume | `applications/services.py:28` `submit_application` | `test_services.py:32` `test_happy_path_creates_application` |
| FR-031 | Prevent duplicate applications | `applications/models.py:32` unique_together + `services.py:57` | `test_models.py:38`, `test_services.py:43` |
| FR-032 | Job seeker tracks status | `applications/views.py:58` `MyApplicationsListView` | `test_views.py:57` `test_only_own_applications_shown` |
| FR-033 | Employer views/filters/sorts applicants | `applications/views.py:100` `JobApplicantsListView` | `test_views.py:135` `test_sort_whitelist_rejects_arbitrary_input` |
| FR-034 | Employer shortlist/reject | `applications/services.py:100` `change_application_status` | `test_services.py:99` `test_valid_transitions_succeed` |
| FR-035 | Interview scheduling for shortlisted candidates | `applications/services.py:143` `schedule_interview` | `test_services.py:147` `test_happy_path_creates_interview` |
| FR-040 | Employer downloads applicant's resume | `applicant_detail.html:90` download link | `test_views.py:174` `test_renders_full_profile` |
| NFR-REL-03 | Transactions on multi-step writes | `@transaction.atomic` on all 3 services | `test_services.py:84` `test_transaction_atomicity` |
| NFR-SEC-05 | RBAC at view level | `applications/permissions.py` (3 mixins) | `test_permissions.py` (12 tests) |
| NFR-PERF-02 | Pagination on list views | `paginate_by = 20` | `test_views.py:111` `test_pagination` |
| NFR-PERF-03 | Indexed frequently-filtered columns | `applications/models.py:34-37` indexes | `test_views.py:92,155` `test_query_count_bounded` |

## 7. Deferred Work (with rationale)

- **Notifications (email + in-app):** Deferred to M8 because the `notifications` app is intentionally empty until then (per `docs/05_mvp_scope.md`'s MVP/Advanced split) — building real notification delivery now would mean building it against an app that doesn't exist yet, or building it twice. `TODO(M8)` stubs are pre-wired in both `applications/services.py` and `applications/signals.py` so the M8 work is a localized, mechanical change rather than a codebase-wide hunt for integration points.
- **ActivityLog / AuditLog writes:** Deferred to M8 for the same reason (the `core.ActivityLog`/`AuditLog` models don't exist yet), with the added architectural reason documented in `signals.py`'s design note: audit entries need an actor, which signals structurally cannot provide, so this work specifically belongs in the service functions (which already accept `actor`) — not a signal handler, however tempting that might look in the moment.
- **SavedJob:** Deferred to M8 per the original MVP scope document — it's a nice-to-have convenience feature (bookmarking a job for later), not part of the core apply/review/hire pipeline M5 exists to deliver.
- **In-app admin approval UI:** Deferred to M7 (Admin Module) — M4 and M5 both needed *an* approval mechanism to unblock testing (employer approval, job publish-approval), so Django's built-in admin was used as a deliberate stand-in throughout, not a shortcut that will need to be revisited under time pressure later — M7's job is specifically to replace that stand-in with a proper in-app workflow.

## 8. Demo Script for Viva

| # | Action | URL / How | Expected Result | Demonstrates |
|---|---|---|---|---|
| 1 | Log in as job seeker A, browse jobs | `/accounts/login/` → `/jobs/` → search | Job list shows published jobs; click into one | FR-043 (M4, context) |
| 2 | Click "Apply now" on a job detail page | `/jobs/<slug>/` | Apply button visible (seeker has active resume) | FR-030 button-state logic |
| 3 | Show the confirm page | `/applications/jobs/<slug>/apply/` | Job summary, active resume filename shown, optional cover letter field | FR-030 |
| 4 | Submit the application | Fill cover letter, submit | Redirects to `/applications/<pk>/`, status shown as "Submitted" | FR-030, FR-032 |
| 5 | Log out, log in as the owning employer | `/accounts/logout/` → `/accounts/login/` | — | Role switch |
| 6 | View "My Jobs" | `/jobs/mine/` | The job row shows "Applicants (1)" | Phase 5 `annotate_applicant_counts` integration |
| 7 | Click through to the applicant list, then the applicant detail | `/applications/manage/job/<slug>/` → `/applications/manage/<pk>/` | Full applicant profile: skills, education, experience, certificates, cover letter, resume download link | FR-033, FR-040 |
| 8 | Show the status dropdown | On the applicant detail page | Only "Under Review", "Shortlisted", "Rejected" are selectable — "Hired" is absent from a `submitted` application | FR-034, dynamic-choice state machine |
| 9 | Move status to "Shortlisted" | Submit the status form | Page reloads; "Schedule interview" button now appears | FR-034 → FR-035 gating |
| 10 | Schedule an interview | Fill date/time (future), mode, location/link | Redirects back to applicant detail; interview details now shown | FR-035 |
| 11 | Log back in as seeker A | `/accounts/login/` | `/applications/<pk>/` now shows "Shortlisted" status and the scheduled interview | FR-032, cross-role data consistency |
| 12 | Show RBAC: wrong-role 403s | Seeker A visits `/applications/manage/job/<slug>/`; employer visits `/applications/mine/` | Both return `403 Forbidden` | NFR-SEC-05 |
| 13 | Show duplicate-apply blocked | Seeker A revisits `/applications/jobs/<slug>/apply/` for the same job | Page shows "You've already applied to this job" with a link to the existing application; no second row created | FR-031 |

## 9. What's Next

M6 (Dashboards MVP) inherits three concrete constraints from M5's work:

- **Rule 3 (annotate → order_by) is critical for dashboard queries.** Any dashboard widget that aggregates counts across jobs/applications (e.g., "applications per job this week") must explicitly re-apply ordering after `.annotate()`, exactly as `EmployerJobListView` now does — this is not optional cleanup, it's a correctness requirement for any paginated or ordered dashboard list.
- **Signals are already firing on `Application`/`Interview`.** `applications/signals.py` logs every application-created and status-changed event today; a "recent activity" dashboard widget could subscribe to the same signals (or read from the same log stream) without requiring any change to the `applications` app itself.
- **Notification/audit `TODO(M8)` stubs are in place and should stay stubs.** M6's dashboards should read from existing model state (`Application.status`, `Job.applicant_count`, etc.) directly — they should not pre-build any notification or audit-log writing of their own, since that work is explicitly scoped to M8 and duplicating it now would create two places that need to agree on the same schema later.
