# M6 — Role-Based Dashboards (MVP) — Completion Summary

**Milestone:** M6 (Role-Based Dashboards)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 6 (this document), single continuous session, 2026-07-05
**Framework:** Django 5.2 (LTS), PostgreSQL-ready (SQLite dev)

---

## 1. What Was Built

M6 gives each of the three user roles a personalized landing page that summarizes their own slice of the platform, replacing the placeholder "account home" page that has stood in since M2. A job seeker sees their profile completion, application pipeline (submitted/active/shortlisted/hired), upcoming interviews, recent applications, and a small set of recommended jobs matched against their skills. An employer sees their company snapshot, job pipeline (draft/published/pending/archived/closed), application pipeline, recent applicants, upcoming interviews, and their top-performing jobs by applicant count — gated behind admin approval, with an "under review" holding page for employers still waiting. An admin sees platform-wide counts (users by role, jobs, applications, companies), a side-by-side pending-approvals queue (employers and jobs awaiting review), and 7-day growth numbers. A single `/dashboard/` URL dispatches every authenticated user to the correct page for their role; the dashboard app itself defines no models by design — every number it shows is computed live from the accounts/jobs/applications/companies data that already exists.

## 2. Architecture Decisions

### Decision: Dashboard-as-dispatcher pattern
- **Context:** Three different dashboards need three different URLs, but there needed to be one canonical "go to your dashboard" destination for the navbar link and the post-login redirect.
- **Options considered:** (1) three separate top-level URLs, with the navbar/login-redirect choosing which one to link to based on role at render time; (2) one dispatcher URL (`/dashboard/`) that redirects to the role-specific URL server-side.
- **Choice:** (2) — `DashboardRedirectView` at `/dashboard/`.
- **Rationale:** A single, role-agnostic link means the navbar and `LOGIN_REDIRECT_URL`/`RedirectAfterLoginView` never need to know about roles at all — that knowledge lives in exactly one place (the dispatcher), not duplicated across every place that needs to link "to the dashboard."
- **Consequence / trade-off:** One extra redirect hop per dashboard visit (302 then the real page) — negligible cost for the architectural simplicity gained.

### Decision: `dashboard/permissions.py` as a thin re-export
- **Context:** Dashboard views need the same three role mixins accounts/permissions.py already defines (`JobSeekerRequiredMixin`, `EmployerRequiredMixin`, `AdminRequiredMixin`).
- **Options considered:** (1) import directly from `accounts.permissions` in every dashboard view; (2) re-export through a same-app `dashboard/permissions.py` module.
- **Choice:** (2) — a 19-line re-export module.
- **Rationale:** Gives dashboard views an own-namespace import (`from dashboard.permissions import ...`) consistent with how `jobs/permissions.py` wraps ownership logic on top of `accounts.permissions.EmployerRequiredMixin` in M4/M5, and creates a deliberate seam: if dashboard-specific permission logic is ever needed (e.g., an `IsApprovedEmployerMixin`), it has an obvious home that doesn't bloat `accounts/`.
- **Consequence / trade-off:** One extra file that does nothing but re-export today — a small amount of indirection paid for future extensibility, matching the same trade M4 already made for `jobs/permissions.py`.

### Decision: Combined pending-approvals count in the navbar, split on the dashboard
- **Context:** The navbar badge needs a single number; the admin dashboard needs to show employers-pending and jobs-pending as distinct, actionable lists.
- **Options considered:** (1) two separate navbar badges (one per approval type); (2) one combined navbar badge, with the breakdown deferred to the dashboard page itself.
- **Choice:** (2).
- **Rationale:** The navbar's job is to signal "there is unreviewed work" at a glance from anywhere in the site — a single number does that. The dashboard's job is to let the admin act on that work — which requires the breakdown. Splitting concerns by page, not duplicating the same breakdown in two places, kept `admin_workload_context` a 2-query function instead of N.
- **Consequence / trade-off:** If M7 wants separate per-type navbar badges, the context processor's return dict just grows (each counter is already isolated as its own query) — no restructuring needed, only addition.

### Decision: `suspended_users_count` uses `is_active=False` as a proxy
- **Context:** FR-050 asks for a suspended-users count, but `accounts.User` has no dedicated `is_suspended` field — only Django's built-in `is_active`.
- **Options considered:** (1) add a migration for `User.is_suspended` now, inside M6; (2) use `is_active=False` as a stand-in, with an explicit code comment naming the real field M7 will add.
- **Choice:** (2).
- **Rationale:** Adding a new field and its associated admin-facing suspend/unsuspend action is exactly M7's (Admin Module) scope, not M6's (Dashboards) — introducing it here would blur milestone boundaries and duplicate work once M7 lands. `is_active=False` is a reasonable semantic proxy for "this account is not currently usable," which is what "suspended" means from the dashboard's point of view today.
- **Consequence / trade-off:** Any account deactivated for a reason *other* than admin suspension (e.g., a future self-deactivation feature) would incorrectly count as "suspended" — acceptable for now since no such feature exists yet, but explicitly flagged as the exact swap point for M7.

### Decision: Single-code-path `_recommended_jobs`
- **Context:** Recommendations need two behaviors — skill-matched jobs when the seeker has skills, and a fallback to newest-published jobs otherwise (or when no jobs match).
- **Options considered:** (1) two independently-written queries, one per branch; (2) one shared `base_qs`, conditionally narrowed.
- **Choice:** (2).
- **Rationale:** Two independently maintained queries for "published, open jobs" would inevitably drift out of sync the first time someone adds a filter to one and forgets the other (exactly the class of bug this project's own Rule 2 exists to prevent in a different context). A single `base_qs` guarantees both paths always agree on what "eligible" means.
- **Consequence / trade-off:** None of note — this is a strictly-better structure with no cost.

### Decision: Second-layer `get()` guard on `EmployerDashboardView`
- **Context:** The dispatcher already routes unapproved employers to the pending page — but a bookmarked or history-cached URL could let an employer land directly on `/dashboard/employer/`, bypassing the dispatcher entirely.
- **Options considered:** (1) trust the dispatcher as the only gate; (2) add a second, redundant approval check inside `EmployerDashboardView.get()` itself.
- **Choice:** (2) — defense in depth.
- **Rationale:** URL dispatchers are a UX convenience, not a security boundary — any URL is directly reachable by anyone who knows it. The real gate has to live on the view that serves sensitive/role-gated content, which is exactly what the second check does; the dispatcher's routing is then just a nicety that skips an unnecessary redirect for the common case.
- **Consequence / trade-off:** A few duplicated lines of approval-checking logic between the dispatcher and the view — an acceptable, small redundancy for a real security property.

### Decision: Combined vs. split query strategy across the three services
- **Context:** `get_admin_stats` computes 4 user-role counts via a single `.aggregate()` with `Count(..., filter=Q(...))`; `get_employer_stats` computes 10 job/application counts via 10 separate `.count()` calls.
- **Options considered:** (1) make every service uniformly use the aggregate-with-conditional-Count pattern; (2) leave `get_employer_stats` as independent counts, matching how it was first written, and flag the inconsistency for later.
- **Choice:** (2) for M6; flagged explicitly for M9.
- **Rationale:** `get_admin_stats`'s counts are genuinely homogeneous (all counting `User` rows, differing only by a `role`/`is_verified` filter), which the aggregate pattern fits naturally. `get_employer_stats`'s ten counts span two different models (`Job` and `Application`) with different filter shapes — collapsing them into one or two aggregates is possible but was judged a query-count optimization, not a correctness issue, and the bound is already tested and stable at 13. Optimizing prematurely here would have traded a working, well-tested implementation for an untested "improvement" mid-milestone.
- **Consequence / trade-off:** `get_employer_stats` runs 13 queries instead of a theoretical ~5 — acceptable today (bound is documented and stable), explicitly logged as an M9 hardening candidate rather than silently left unexamined.

### Decision: Chart.js placeholder as a visible bordered card, not a hidden div
- **Context:** FR-051 (Chart.js) is explicitly deferred to M8, but the dashboards needed to acknowledge that analytics are coming, not just silently omit the section.
- **Options considered:** (1) omit any mention of analytics until M8 actually builds it; (2) render a visible, bordered "Analytics visualization — coming soon" card on every stats-bearing dashboard.
- **Choice:** (2).
- **Rationale:** A visible placeholder signals to both the end user and a future maintainer (or examiner) exactly where the M8 work plugs in, and reserves the layout space now so M8 doesn't have to redesign the page around a chart that didn't previously have room. Omitting it silently would make the MVP feel unfinished rather than deliberately scoped.
- **Consequence / trade-off:** None — purely additive, zero behavior risk since it's static text with no chart library imported.

### Decision: Analytics visualization deferred to M8 (confirmed, not forgotten)
- **Context:** Chart.js was in the original module wish-list; M6's scope had to draw a line somewhere.
- **Options considered:** (1) build a minimal Chart.js integration now since the data (e.g., `jobs_by_category`) is already computed; (2) hold the entire charting layer for M8 as originally scoped.
- **Choice:** (2).
- **Rationale:** `docs/05_mvp_scope.md` explicitly places charts in the "Advanced/Phase-2" bucket, to be built "once there's real data flowing" — M6 is the milestone that makes that data exist and computable (`jobs_by_category` is already a ready-made dict for M8's first chart), but wiring an actual charting library is new frontend surface area deserving its own milestone, not a rider on the dashboards milestone.
- **Consequence / trade-off:** None — this is honoring the existing scope document, not a new call made under pressure.

### Decision: `RedirectAfterLoginView` one-line seam change
- **Context:** M2 left `RedirectAfterLoginView` in place specifically as a documented placeholder ("each destination becomes a real dashboard once the Dashboard module (M6) is implemented").
- **Options considered:** (1) point `LOGIN_REDIRECT_URL` directly at `dashboard:home`, bypassing `RedirectAfterLoginView` entirely; (2) change the one line inside `RedirectAfterLoginView.get()` that decides the destination.
- **Choice:** (2).
- **Rationale:** Option (1) would have left `RedirectAfterLoginView` as dead, unreachable code — a prior milestone's deliberate extension point, orphaned to satisfy a literal instruction. Codified as **Rule 8** during the Phase 0 audit: honor a seam a prior milestone left in place rather than routing around it.
- **Consequence / trade-off:** None — this was strictly the smaller, more correct diff.

## 3. Bugs Caught (and Why That Matters)

**Notable outcome: zero bugs surfaced during test-writing.**

This is not weaker testing — it's the maturity of the rule discipline built up over M5 and applied from the start in M6. M5's Phase 6 (test-writing) caught 3 real bugs while writing tests: a template-recursion bug, a reverse-accessor scoping bug, and an uncovered permission-mixin branch. M6's Phase 5 (test-writing) caught 0. The bug classes that would previously have been caught at test time were instead caught earlier, at design or audit time:

- **Rule 3 (annotate + order_by)** — caught at Phase 1 design time, not Phase 5 test time. `top_performing_jobs` used the M5 `annotate_applicant_counts` helper with an explicit `.order_by()` chained at the call site from the moment it was written, because the rule was already known before a single line of `dashboard/services.py` existed.
- **Rule 6 (assertNumQueries bounds)** — every service function had a query bound designed to be measured, not retrofitted after the fact. Calibration (initial estimate → observed number) was still needed in 3 of 5 cases — that's expected and healthy, not a bug; the *bound itself* was never wrong in a way that indicated a real N+1 or query explosion.
- **Rule 7 (test_func coverage)** — Phase 5's test suite was written to cover every branch of every mixin's `test_func()` from the start, rather than discovering a gap via the coverage report afterward (which is exactly how M5 caught its permission gap).
- **Rule 8 (honor prior seams)** — the Phase 0 audit caught the `RedirectAfterLoginView`/`LOGIN_REDIRECT_URL` choice *before* any code was written, not as a bug in already-written code.
- **Rule 9 (codebase security precedence)** — the Phase 2 audit caught the `is_superuser` fallback that would have created a redirect-then-403 loop *during design review of the draft*, before it was ever committed to `dashboard/views.py`.

**Calibration corrections made (not bugs):**
- 3 `assertNumQueries` bounds adjusted from initial estimates (9/9/11 guessed) to observed numbers (9/13/12 actual), each with a corrected, accurate breakdown comment — the same "guess, measure, document" discipline M5 established, applied without incident.
- 1 URL-encoding assumption fixed in a test (`next=/dashboard/seeker/` is not percent-encoded by Django; the test's expected string was wrong, not the app).
- 1 flake8 line-length fix, resolved by folding five repetitive `make_application()` calls into a loop — a genuine readability improvement, not just a line-length dodge.

**Environmental observation (not a bug):** `django.test.Client()` used outside a `TestCase` (e.g., in an ad-hoc `manage.py shell` script) does not populate `response.context` — the template-rendered signal instrumentation that populates it is a `TestCase`-scope hook, not a general `Client` feature. This surfaced during Phase 3's shell-based smoke tests, where `response.context` was unexpectedly `None`; verification was completed instead via direct service-function calls and rendered-HTML string checks. Phase 5's real `TestCase`-based tests use `response.context` normally, with no such issue. Documented here as a Django-internal caveat for any future maintainer running similar shell diagnostics.

## 4. Codified Project Rules (cumulative, M5 + M6)

- **Rule 1:** `{% comment %}...{% endcomment %}` only — never `{# ... #}` for a multi-line comment in any Django template.
- **Rule 2:** Reverse accessors in templates (`foo.bar_set.all`, `obj.things.first`) are forbidden unless genuinely unscoped; anything needing "the current X" must be pre-filtered in the view/service and passed as explicit context.
- **Rule 3:** Any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit `.order_by(...)` — `Meta.ordering` does not survive a `GROUP BY`.
- **Rule 4:** Verify by consequence — when an operation requires a specific order to succeed (e.g., fixture cleanup), that's positive evidence the underlying constraints are actually live.
- **Rule 5:** Factory defaults must avoid silent UNIQUE collisions — explicit unique-field arguments or an auto-generated suffix, applied consistently within one factories module.
- **Rule 6:** `assertNumQueries` bounds assert stability-under-scale, not a literal guessed count — every bound needs a comment breaking down what composes the number.
- **Rule 7:** Every branch in every `test_func()` must be exercised by a test — coverage gaps in permission-mixin logic are P0.
- **Rule 8 (new in M6):** When a prior milestone left a seam or extension point in place, use it rather than working around it — orphaning prior code to satisfy a literal instruction is scope debt.
- **Rule 9 (new in M6):** When a draft implies a security model that differs from what the codebase actually enforces, the codebase wins — silently widening an authorization check (e.g., adding an `or is_superuser` clause not backed by the actual permission mixin) is a real vulnerability, not a robustness improvement.

## 5. Metrics Delta

| Metric | Before M6 | After M6 | Delta |
|---|---|---|---|
| Total tests | 114 | 192 | +78 |
| `dashboard/` line count (excl. migrations/tests) | 0 | ~330 (services 256, views 116, permissions 19, context_processors 43, urls 17, templates ~380) | +~330 code, +~380 templates |
| `dashboard/` test line count | 0 | ~640 (test_services ~450, test_permissions ~150, test_views ~155, test_context_processors ~85) | +~640 |
| `dashboard/` coverage | N/A | 100% | new |
| `applications/` coverage | 99% | 99% | unchanged |
| `accounts/` coverage | 91% | 91% | unchanged |
| Full-suite runtime | ~67-72s | ~110s | +38-43s |
| flake8 status | clean | clean | unchanged |
| Templates added | — | 4 pages + 1 partial (`_stat_tile.html`) | +5 |
| Codified rules | 7 (M5) | 9 (M5 + M6) | +2 |

## 6. FR/NFR Traceability Matrix

| FR/NFR | Requirement | Implementation | Test |
|---|---|---|---|
| FR-048 | Employer dashboard: jobs, applications, applicants | `dashboard/services.py:123` `get_employer_stats` | `test_services.py:271` `EmployerStatsTests` |
| FR-049 | Job seeker dashboard: profile %, applications, interviews, recommendations | `dashboard/services.py:78` `get_job_seeker_stats` | `test_services.py:127` `JobSeekerStatsTests` |
| FR-050 | Admin dashboard: platform-wide counts | `dashboard/services.py:186` `get_admin_stats` | `test_services.py:369` `AdminStatsTests` |
| FR-051 | Chart.js analytics | ⏸ Deferred to M8 — placeholder cards only | — |
| NFR-PERF-02 | Pagination on list views | Dashboards use capped `[:5]`/`[:10]` slices, not pagination (by design — summary view) | N/A (see checklist rationale) |
| NFR-PERF-03 | Indexed frequently-filtered columns | Reuses `Application.Meta.indexes` (M5), `Job.Meta.indexes` (M4) | `test_query_count_bounded` × 3 |
| NFR-SEC-05 | RBAC at view level | `dashboard/permissions.py` re-export + view mixin composition | `test_permissions.py` (23 tests) |
| Rule 8 | Honor prior seams | `accounts/views.py:100-101` one-line change | Manual verification, Phase 2 |
| Rule 9 | Codebase security precedence | `dashboard/views.py:22-52` no `is_superuser` fallback | `test_superuser_without_admin_role_gets_403` |

## 7. Deferred Work (with rationale)

- **FR-051 Chart.js visualizations → M8.** `docs/05_mvp_scope.md` explicitly scopes charts to Advanced/Phase-2, gated on "real data flowing" — M6 is precisely the milestone that makes that data exist (`jobs_by_category` is already chart-ready); wiring an actual charting library is separate frontend scope deserving its own milestone.
- **`User.is_suspended` dedicated field → M7.** Introducing a new field + admin-facing suspend/unsuspend action is Admin Module (M7) scope. Migration plan sketch: add `is_suspended = models.BooleanField(default=False)` to `accounts.User`, migrate, then swap `dashboard/services.py`'s `User.objects.filter(is_active=False).count()` to `User.objects.filter(is_suspended=True).count()` — a one-line service change once the field exists, plus M7's own admin action UI to set it.
- **`notifications_context` real wiring → M8.** The `notifications` app is intentionally empty until M8; the stub exists now so the navbar template never needs to change when M8 lands — only the context processor's return value does.
- **Admin approval UI in-app → M7.** M6's admin dashboard links "Review" actions straight to Django admin change pages (`admin:accounts_employerprofile_change`, `admin:jobs_job_change`) with `Temporary until M7` comments marking every such link — M7 replaces these with proper in-app approve/reject views.
- **`saved_jobs_count` real wiring → M8.** `SavedJob` is scoped to M8 per the original MVP document; the stub names its exact replacement (`core.services.count_saved_jobs`).
- **`get_employer_stats` query optimization → M9.** 13 queries is stable and tested, but the 10 individual `.count()` calls are a candidate to collapse into 1-2 aggregate queries (matching `get_admin_stats`'s pattern) during M9's dedicated hardening pass — not urgent enough to risk destabilizing a working, tested implementation mid-milestone.

## 8. Demo Script for Viva

| # | Action | Expected Result | Demonstrates |
|---|---|---|---|
| 1 | Log in as a job seeker | Automatic redirect: login → `RedirectAfterLoginView` → `/dashboard/` (dispatcher) → `/dashboard/seeker/` | Rule 8 seam, dispatcher pattern |
| 2 | View the seeker dashboard | Profile completion progress bar with real percentage | FR-049 |
| 3 | Scroll through stats | Application stat tiles, recent applications with status badges, upcoming interviews (if any) | FR-049, `_status_badge.html` reuse |
| 4 | Scroll to recommendations | Recommended jobs list — skill-matched if the seeker has skills set, otherwise newest-published fallback | FR-049, `_recommended_jobs` |
| 5 | Log out, register/log in as a new (unapproved) employer | Automatic redirect to `/dashboard/employer/pending/`, **not** the employer dashboard | Two-tier guard: dispatcher + `EmployerDashboardView.get()` |
| 6 | Explain the pending page | "Under review" copy, link to edit company profile while waiting | FR-019 gate reflected in UX |
| 7 | Approve the employer via Django admin, log back in | Full employer dashboard: job stats, application stats, recent applicants, top-performing jobs | FR-048 |
| 8 | Log in as admin | Platform-wide stat tiles, pending-approvals two-column layout, 7-day recent-activity numbers | FR-050 |
| 9 | Point out the navbar | Admin sees a warning badge next to "Dashboard" showing the combined pending-approvals count | Context processor integration |
| 10 | Attempt cross-role access | Seeker on `/dashboard/admin/` → `403`; employer on `/dashboard/seeker/` → `403`; a superuser without `role="admin"` on `/dashboard/admin/` → `403` | NFR-SEC-05, Rule 9 |
| 11 | Attempt to view another employer's applicants via dashboard data | Confirm `get_employer_stats` never leaks cross-company data (already covered by `test_only_own_company_jobs_counted`) | Data isolation |
| 12 | Run the query-count test live | `python manage.py test dashboard.tests.test_services.EmployerStatsTests.test_query_count_bounded` → passes, prints nothing surprising | Rule 6 — dashboard performance is a tested contract, not incidental |

## 9. What's Next

M7 (Admin Module, in-app UI) inherits these concrete constraints from M6:

- **Rule 8 applies directly to M7's own work.** M6's admin dashboard links "Review" straight to Django admin change pages, each marked with a `Temporary until M7` comment in the template — these are M6's own seams for M7 to honor (i.e., replace with in-app URLs) rather than work around.
- **`User.is_suspended` field introduction is coordinated, not independent.** When M7 adds the field and its management UI, `dashboard/services.py::get_admin_stats`'s `suspended_users_count` proxy (`is_active=False`) must be swapped to the real field in the same change — the M6 completion summary (this document) is the authoritative pointer for that swap.
- **The `Temporary until M7` breadcrumbs are the exact swap points** — `dashboard/templates/dashboard/admin_dashboard.html` lines 47, 67, and 106 each mark a specific link to replace.
- **Rules 1–9 all continue to apply** without exception — M7 does not get a grace period on any of them.
