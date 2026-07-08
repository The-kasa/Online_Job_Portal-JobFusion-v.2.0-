# M7 — Admin Module (In-App UI) — Completion Summary

**Milestone:** M7 (Admin Module, In-App UI)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 8 (this document), single continuous session, 2026-07-06
**Framework:** Django 5.2 (LTS), PostgreSQL-ready (SQLite dev)

---

## 1. What Was Built

M7 gives platform administrators a complete in-app moderation workflow, replacing the "click through to Django admin" placeholders M6 left in place. An admin can now review and approve or reject pending employer registrations, review and approve, reject, or suspend job postings — including suspending a job directly from its own public detail page — view and search every user on the platform with filters for role and suspension state, drill into any user's full profile, suspend or reactivate their account with a recorded reason, and create, edit, or delete job categories. Every moderation action is wrapped in a database transaction, gated by the same admin-only permission check at the view layer (never just hidden in a template), and covered end to end by an automated test suite that grew from 192 to 332 tests over the milestone. The Django admin site itself was not removed — it's kept as a demoted "advanced" fallback link — but it is no longer the primary way an admin does day-to-day moderation work.

## 2. Architecture Decisions

### Decision: `Job.Status.SUSPENDED` as a first-class enum member, not a reuse of `ARCHIVED`
- **Context:** FR-054 needs a way to represent "an admin took this published job down," distinct from an employer archiving their own listing. The two events look similar (job stops being publicly visible) but mean different things for who can see why and whether it can be reinstated.
- **Options considered:** (1) reuse the existing `Job.Status.ARCHIVED` value for admin suspensions too, distinguished only by which reason field is populated; (2) add a new `SUSPENDED` enum member and migration.
- **Choice:** (2).
- **Rationale:** The initial instinct going into Phase 2 was to lean toward reuse, on the assumption that adding a new enum member plus migration was heavier-weight than necessary for what looked like a cosmetic distinction. An empirical check (a temporary model edit plus `makemigrations --dry-run`) reversed that assumption: adding `SUSPENDED` turned out to be a single trivial `AlterField` with no data migration, not the heavier change it was assumed to be — at which point reusing `ARCHIVED` stopped being the cheaper option and became the option that conflates two semantically different events under one status value. This was surfaced to the user via `AskUserQuestion` before proceeding.
- **Consequence / trade-off:** One additional migration (`jobs/migrations/0003_job_suspension_reason_alter_job_status.py`), and status-color/badge mappings needed one more entry (`"suspended": "danger"`) — both cheap, one-time costs for a status model that doesn't silently conflate employer self-archival with admin enforcement.

### Decision: `Job.suspension_reason` as a dedicated field, not shared with `rejection_reason`
- **Context:** Both rejection and suspension need to record admin-authored free text explaining the action.
- **Options considered:** (1) reuse the existing `Job.rejection_reason` field for both events, distinguished by status; (2) add a second, dedicated `suspension_reason` field.
- **Choice:** (2).
- **Rationale:** Codified as Rule 12 during Phase 2: when two conceptually distinct events populate the same field with the same shape of data, that's a signal for a second field, not evidence the first field can be stretched to cover both. `accounts.User` already needed its own `suspension_reason` for FR-055 (a model with no `rejection_reason` at all) — that symmetry (one model needing only a suspension reason, the other needing both, distinctly) reinforced that `Job` needed two separate fields rather than one overloaded one.
- **Consequence / trade-off:** One extra column and one extra `AlterField`/`AddField` migration — negligible cost against avoiding a field whose meaning depends on reading the status column to disambiguate.

### Decision: Inline confirmation UX (8 templates, not 11)
- **Context:** The initial plan sketched 11 templates, including dedicated confirmation pages for reject/suspend actions with reasons.
- **Options considered:** (1) build separate confirmation pages for every reason-bearing action (11 templates); (2) audit M5's established UX pattern first and follow it if one already exists.
- **Choice:** (2) — inline forms in Bootstrap-collapse panels within the existing list-item cards, matching M5's `applicant_detail.html` precedent, reducing the template count to 8.
- **Rationale:** M5 already solved "confirm an action with a required reason" via an inline collapsible form rather than a page navigation — introducing a second, inconsistent pattern for the same interaction shape in M7 would be needless UI drift for no functional gain.
- **Consequence / trade-off:** None of note — this is a strictly smaller diff that also matches the rest of the app's conventions.

### Decision: Django admin link retained, demoted to "advanced fallback"
- **Context:** M6 left `Temporary until M7` breadcrumbs pointing at Django admin change pages for employer/job approvals and category management; M7 replaces those workflows in-app.
- **Options considered:** (1) remove the Django admin link entirely now that in-app moderation exists; (2) keep it, relabeled and visually demoted.
- **Choice:** (2) — relabeled "Django admin (advanced)", demoted to `btn-sm` styling, positioned after the in-app "Manage categories" link.
- **Rationale:** Django admin still offers direct, unstructured access to every model field — useful for one-off operational fixes (e.g., correcting a bad data entry) that the purpose-built in-app UI deliberately doesn't expose. Removing it would take away a legitimate power-user escape hatch for no safety gain, since it's already gated by Django's own `is_staff`/superuser permission model, separate from the in-app `AdminRequiredMixin` gate.
- **Consequence / trade-off:** Two admin surfaces now coexist (in-app UI as primary, Django admin as secondary) — an acceptable, explicitly documented redundancy rather than an accidental one.

### Decision: `accounts/services.py` at 366 lines, split deferred to M9
- **Context:** M7 added 4 new functions (`approve_employer`, `reject_employer`, `suspend_user`, `reactivate_user`) to a file that already held M2/M3's `send_verification_email` and `recalculate_profile_completion`, bringing the file to 366 lines.
- **Options considered:** (1) split the file now into e.g. `accounts/services/verification.py` + `accounts/services/moderation.py`; (2) leave it as one file for M7, flag the length for a future pass.
- **Choice:** (2).
- **Rationale:** All 6 functions are genuinely "accounts business logic" — there's no natural, non-arbitrary seam that separates them today, and splitting a working, well-tested file mid-milestone for a line-count concern alone (not a maintainability crisis) would be exactly the kind of speculative restructuring this project's own conventions discourage.
- **Consequence / trade-off:** A single larger file for now — flagged explicitly as an M9 candidate rather than silently left unexamined.

### Decision: Admin-only inline suspend form added to the public `job_detail.html`
- **Context:** FR-054 requires admins to be able to suspend a *published* job, but no admin-facing list view in the original M7 plan ever surfaces already-published jobs (the pending-jobs queue only shows jobs awaiting approval) — a genuine UX gap discovered mid-Phase-5a, not present in the original spec.
- **Options considered:** (1) build a new admin-facing "browse all published jobs" list view; (2) add the suspend form directly to the existing public job detail page, gated to admins only.
- **Choice:** (2), confirmed via `AskUserQuestion`.
- **Rationale:** `job_detail.html` is already the one page every job (published or not) has a canonical URL for — job seekers, employers, and admins all reach a given job through the same page. Building a second, admin-only "browse jobs" list would duplicate `JobListView`'s filtering/search/pagination machinery for a single new action.
- **Consequence / trade-off:** `JobDetailView.get_context_data()` (a `jobs` app view) gained a small M7-aware branch (`if user.role == "admin" and job.status == PUBLISHED: ctx["suspend_job_form"] = SuspendJobForm()`) — a cross-app dependency from `jobs` to `dashboard.forms`, mitigated with a local import to avoid a module-load-time hard dependency, matching the existing `applications` local-import pattern already used in the same method.

### Decision: Single dispatch view per resource for approve/reject/suspend, keyed by an `action` URL kwarg
- **Context:** Employers, jobs, and users each have 2-3 related moderation actions (approve/reject; approve/reject/suspend; suspend/reactivate).
- **Options considered:** (1) one `FormView` subclass per action (6-7 total view classes); (2) one `FormView` subclass per *resource*, dispatching on an `action` URL kwarg via `get_form_class()`.
- **Choice:** (2) — `EmployerActionView`, `JobActionView`, `UserActionView`.
- **Rationale:** The three actions per resource share everything except which form class validates the reason and which service function gets called — a `get_form_class()` lookup keyed by `self.kwargs["action"]` (falling back to `Http404` for an unrecognized action) captures that shared shape in one class instead of three near-duplicate ones per resource.
- **Consequence / trade-off:** `form_valid()` needs an `if/elif` branch per action instead of being trivially one-action-per-class — an acceptable trade for avoiding 3-4 extra, nearly-identical view classes.

### Decision: The suspension-logging signal receiver deliberately omits actor and reason
- **Context:** `on_user_suspension_state_changed` (`accounts/signals.py`) fires on every `User.save()` that flips `is_suspended`, but the *service* function (`suspend_user`/`reactivate_user`) already logs the actor and reason at the point of the call.
- **Options considered:** (1) have the signal receiver also log actor/reason, duplicating the service's log entry; (2) have the signal log only what's derivable from the model instance itself (user id, username), leaving actor-scoped context to the service.
- **Choice:** (2).
- **Rationale:** A `post_save` signal receiver only ever receives the saved instance — it has no reliable way to know *who* triggered the save or *why*, short of the caller stashing that context somewhere the signal can read it (a fragile, easy-to-forget pattern). The service function is the one place that genuinely has actor and reason in scope, so it's the correct, single owner of that log entry; the signal's job is narrower and different — confirming the state transition happened at all, observable independent of which code path caused it.
- **Consequence / trade-off:** Two separate log entries exist for one suspension event (`accounts.services`'s actor-aware entry, `accounts.signals`'s narrower one) — intentional, not duplicated effort, since they answer different questions ("who did this and why" vs. "did this state change happen").

### Decision: `reject_employer` deletes the `EmployerProfile` rather than marking it rejected
- **Context:** FR-053 needs a terminal outcome for a rejected employer registration.
- **Options considered:** (1) add a `REJECTED` status value to `EmployerProfile` and keep the row; (2) delete the `EmployerProfile` (cascading to the `User` via the existing M2 `OneToOneField(on_delete=CASCADE)`).
- **Choice:** (2).
- **Rationale:** A rejected registration with no path forward (the user must re-register from scratch to try again) is dead weight with no future read path — keeping it around only adds a status value nothing else needs to check. Deletion also frees the email/username for a legitimate fresh registration attempt.
- **Consequence / trade-off:** The audit trail must be captured *before* deletion, not after — `reject_employer` logs the rejection reason and actor via `logger.info()` immediately before calling `.delete()`, so the M8 `AuditLog` TODO stub (which will eventually persist this) has the data available at the correct point in the function, not reconstructed from a since-deleted row.

### Decision: `UserDetailView` renders the suspend form in place, no separate confirmation page
- **Context:** Same shape of decision as the "inline confirmation UX" ADR above, specific to the user-suspension action panel.
- **Options considered:** (1) a dedicated `/dashboard/admin/users/<pk>/suspend/` confirmation page; (2) an inline Bootstrap-collapse form within `user_detail.html`'s existing action card.
- **Choice:** (2), consistent with the same M5 `applicant_detail.html` precedent cited above.
- **Rationale:** Consistency — once the inline-confirmation pattern was established for employer/job actions, introducing a different pattern for the one remaining reason-bearing action (user suspension) would be an unexplained inconsistency for the same interaction shape.
- **Consequence / trade-off:** None — same reasoning and same benefit as the templates-count decision.

### Decision: Rule 6 (`assertNumQueries`) scoped to exclude single-object mutation services
- **Context:** M7's 7 new service functions (`approve_employer`, `reject_employer`, `suspend_user`, `reactivate_user`, `approve_job`, `reject_job`, `suspend_job`) all mutate exactly one target object per call.
- **Options considered:** (1) apply Rule 6's `assertNumQueries` discipline uniformly, including these services; (2) recognize that a single-object mutation's query count is constant by construction and doesn't need a scale-stability guard.
- **Choice:** (2) — codified explicitly during the Phase 7b-i GO as a scope clarification, not a new rule.
- **Rationale:** Rule 6 exists to catch query counts that grow with data volume (N+1 patterns in lists/aggregations). A function that always operates on exactly one row read once and written once has no such growth axis — writing an `assertNumQueries` test for it would pass regardless of whether the function is well- or poorly written, providing no regression-catching value. Applying it there would be test theater, not test discipline.
- **Consequence / trade-off:** `test_admin_services.py` has zero `assertNumQueries` calls — flagged and explained transparently in the Phase 7b-i report rather than silently omitted, so the absence reads as a deliberate scope boundary, not a gap.

## 3. Bugs Caught (and Why That Matters)

**Notable outcome: M7 caught 11 events across 8 phases** — more than M5 (3, caught during test-writing) and M6 (0). This is not a regression in the rule discipline built up over M5/M6; it's a direct consequence of M7's larger blast radius. Unlike M6 (which added an entirely new, self-contained app), M7 modified existing scaffolding at every layer — the schema (`User`, `Job`), a pre-existing services file (`accounts/services.py`), a pre-existing signals file (`accounts/signals.py`), and three separate prior-milestone seams (M4's job templates, M5's UX patterns, M6's dashboard templates). More surface area touched meant more chances for a stale assumption about that surface area to be wrong — and the rule discipline caught every one of them before or during test-writing, none in production.

1. **`accounts/services.py` overwrite** (Phase 2)
   - *How discovered:* `python manage.py check`/test run immediately after the `Write` call failed with a cascading `ImportError` across the whole suite.
   - *Root cause:* The file was treated as new (since M7 was adding new functions to it) and written via `Write` without first reading its existing M2/M3 content (`send_verification_email`, `recalculate_profile_completion`), silently deleting 9 call sites' worth of dependency.
   - *Fix:* Reconstructed the exact original content from conversation history and merged it with the new M7 functions.
   - *Lesson:* Codified as Rule 11 — verify a file's existing content before any `Write`-style full-file replacement, even (especially) when the *reason* you're touching it is to add something new.

2. **"Engineering" category-name collision** (Phase 3)
   - *How discovered:* A smoke test failed with a `UNIQUE constraint` error that looked, at first glance, like a form validation bug.
   - *Root cause:* Stale dev-DB fixture data (a pre-existing `"Engineering"` category row) collided with the test's own category name — the constraint was doing exactly its job.
   - *Fix:* No code fix needed — recognized as correct enforcement, test data adjusted instead.
   - *Lesson:* Codified as Rule 13 — a failing assertion that's actually correct constraint enforcement is signal, not noise; fixing the code to make such a test pass would be fixing something that wasn't broken.

3. **`pending_jobs.html` template-fallback anomaly** (Phase 4a)
   - *How discovered:* `PendingJobsListView` rendered *something* that looked plausible during an early manual check, but the content didn't match what the view's own context implied.
   - *Root cause:* Django's `ListView` template resolution walks both the explicit `template_name` and an implicit `<app_label>/<model_name>_list.html` fallback — since `dashboard/admin/pending_jobs.html` didn't exist yet at that point in the phase, Django silently fell back to `jobs/job_list.html`.
   - *Fix:* Flagged in Phase 4a, resolved in Phase 5a by building `pending_jobs.html` first (the phase's designated opening item), then re-verifying template resolution explicitly.
   - *Lesson:* Codified as Rule 14 — explicit template names must be verified as the *only* resolvable path, not assumed correct just because a template happened to render without a 500 error.

4. **`STATUS_COLOR` dict gap** (Phase 4b)
   - *How discovered:* A live-rendering check showed a `suspended`-status badge rendering as `text-bg-secondary` ("secondary" gray) instead of the expected `text-bg-danger` ("danger" red).
   - *Root cause:* Phase 2's plan had asserted the `STATUS_COLOR` dict was already extended to cover `Job.Status` values — that claim was false; the dict had zero `Job.Status` entries at that point, only `Application`/`Interview` status entries.
   - *Fix:* Added 5 entries additively (`draft`, `pending_approval`, `published`, `archived`, `suspended`), then regression-checked that `PUBLISHED` still rendered `"success"` correctly.
   - *Lesson:* Codified as Rule 15 — a prior phase's own summary/claim is not evidence; every claim must be independently re-verified against the actual codebase.

5. **`rejection_reason` UX gap** (Phase 4b)
   - *How discovered:* While integrating M7's status badges into `job_detail.html`, noticed there was no employer-facing surface at all showing *why* their job was rejected — a pre-existing gap from M4/M5 that M7's own integration work happened to expose.
   - *Root cause:* `Job.rejection_reason` was captured by the (pre-M7) rejection flow but never rendered anywhere in the UI.
   - *Fix:* Added the rejection/suspension alert banner to `job_detail.html` as a natural extension of the badge-integration work already underway.
   - *Lesson:* Not a Rule-numbered lesson on its own — an example of a milestone's integration work surfacing an adjacent, previously-invisible gap, worth closing opportunistically rather than ignoring because it predates the current milestone.

6. **`VariableDoesNotExist` on `suspended_by=None`** (Phase 5a)
   - *How discovered:* A rich-fixture rendering test (deliberately including an *unsuspended* user in the fixture set, not just suspended ones) crashed with `VariableDoesNotExist` instead of rendering the expected placeholder.
   - *Root cause:* `{{ target_user.suspended_by.get_full_name|default:target_user.suspended_by.username|default:"—" }}` — Django's `default` filter resolves its *argument* strictly; when `suspended_by` is `None`, resolving `target_user.suspended_by.username` itself raises before `default` ever gets a chance to catch anything.
   - *Fix:* Replaced the filter chain with an explicit `{% if target_user.suspended_by %}...{% else %}—{% endif %}` guard.
   - *Lesson:* Codified as Rule 16 — a test/verification pass is only as complete as the fixture states it exercises; both populated and empty/null states must be covered, and chained `default` filters are unsafe on nullable relationships.

7. **Admin-suspend-on-published UX gap** (Phase 5a)
   - *How discovered:* Auditing FR-054 against the planned view set revealed no admin-facing view ever reaches an already-published job — the pending-jobs queue only shows jobs awaiting approval.
   - *Root cause:* The original Phase 4a view/URL plan covered approve/reject (both act on pending jobs) but never accounted for suspend needing to act on an already-published job, which lives outside that queue entirely.
   - *Fix:* Added the admin-only inline suspend form to the public `job_detail.html`, gated on `role == "admin"` and `status == PUBLISHED` (see ADR above), confirmed via `AskUserQuestion` before implementing.
   - *Lesson:* A gap surfaced by deliberately auditing "can every stated user story actually be exercised through the planned UI," not just "does every planned view work as designed."

8. **Orphaned `suspseeker_b64d29` fixture** (Phase 5b)
   - *How discovered:* A later verification run in Phase 5b unexpectedly failed against fixture data that shouldn't have existed.
   - *Root cause:* A Phase 5a shell smoke-test script crashed mid-run; its cleanup step lived as a trailing line after the crash point rather than in a `finally` block, so the fixture it created was never removed.
   - *Fix:* Manually cleaned up the orphaned row; all subsequent shell smoke-test scripts restructured to use `try`/`finally`.
   - *Lesson:* Codified as Rule 17 — fixture cleanup in ad-hoc scripts must survive a mid-script crash, not just the happy path.

9. **TODO-format contradiction** (Phase 6)
   - *How discovered:* A draft claimed `applications/signals.py`'s established TODO convention used a colon-dash format (`# TODO: M8 — ...`); reading the actual file showed a parenthetical format (`# TODO(M8): ...`) instead.
   - *Root cause:* Same class of issue as event #4 — a claim about existing codebase convention that wasn't independently re-verified before being repeated.
   - *Fix:* Corrected the new receiver's TODO comment to match the actual, verified convention.
   - *Lesson:* A style-level instance of Rule 15 — conventions, not just facts, must be checked against the file, not assumed from a description of the file.

10. **`_live_receivers()` tuple-return** (Phase 6)
    - *How discovered:* A smoke-test script's receiver-count check produced a number that looked plausible (2) but turned out to be measuring the wrong thing entirely.
    - *Root cause:* Django 5.2's `Signal._live_receivers(sender=...)` returns a `(sync_receivers, async_receivers)` tuple, not a flat list as in older Django versions the script's author (implicitly) assumed; treating the tuple as a flat list and taking its length happened to produce a coincidentally plausible-looking count (the tuple itself has length 2).
    - *Fix:* Corrected the script to unpack the tuple and count only the actual receiver list contents.
    - *Lesson:* Codified as Rule 18 — a smoke-test result that "looks coincidentally right" must be verified against the actual return type/shape of the API in the installed framework version, not trusted on a plausible-looking number alone.

11. **`dashboard/views.py` at 94% coverage** (Phase 7b-ii)
    - *How discovered:* A coverage run after the view/permission/template test files were written and passing came back at 94%, not the 100% M6 had established as the dashboard app's baseline.
    - *Root cause:* The `except <DomainError>` branches in all three `ActionView`s' `form_valid()`, both `form_invalid()` handlers on the job/user action views, and the `?suspended=0` filter branch in `UsersListView.get_queryset()` were never exercised — real, meaningful error-handling and filter paths, not incidental gaps.
    - *Fix:* Rather than accepting 94% as "good enough" (it already cleared the phase's stated >90% target), the 6 missing lines were read individually, judged to be real business-logic paths worth testing, and closed with 6 additional targeted tests.
    - *Lesson:* A coverage number clearing its target threshold is not the same as a coverage number with no meaningful gaps — the discipline is to read what's actually missing before deciding whether the number is acceptable.

## 4. Codified Project Rules (cumulative, M5 + M6 + M7)

- **Rule 1:** `{% comment %}...{% endcomment %}` only — never `{# ... #}` for a multi-line comment in any Django template.
- **Rule 2:** Reverse accessors in templates (`foo.bar_set.all`, `obj.things.first`) are forbidden unless genuinely unscoped; anything needing "the current X" must be pre-filtered in the view/service and passed as explicit context.
- **Rule 3:** Any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit `.order_by(...)` — `Meta.ordering` does not survive a `GROUP BY`.
- **Rule 4:** Verify by consequence — when an operation requires a specific order to succeed, that's positive evidence the underlying constraints are actually live.
- **Rule 5:** Factory defaults must avoid silent UNIQUE collisions — explicit unique-field arguments or an auto-generated suffix, applied consistently within one factories module.
- **Rule 6:** `assertNumQueries` bounds assert stability-under-scale, not a literal guessed count — every bound needs a comment breaking down what composes the number. **Scoped in M7:** does not apply to single-object mutation services whose query count is constant by construction.
- **Rule 7:** Every branch in every `test_func()` must be exercised by a test — coverage gaps in permission-mixin logic are P0.
- **Rule 8:** When a prior milestone left a seam or extension point in place, use it rather than working around it.
- **Rule 9:** When a draft implies a security model that differs from what the codebase actually enforces, the codebase wins — `is_superuser` is never a substitute for the actual role check.
- **Rule 10 (new in M7):** State transitions requiring 2+ atomic flag flips must be tested via observable behavior (e.g., `authenticate()` returning `None`/non-`None`), not just flag-value assertions.
- **Rule 11 (new in M7):** Verify a file's existing content before any full-file `Write`, even when the reason for touching it is to add something new — extends Rule 4's "verify by consequence" to file-level operations.
- **Rule 12 (new in M7):** Avoid semantic overloading of fields — when two conceptually distinct events populate the same field with the same shape of data, each gets its own field; symmetry with a related model is a strong signal a second field is warranted.
- **Rule 13 (new in M7):** Diagnose before fixing — a failing assertion that's actually correct constraint enforcement (UNIQUE, `ValidationError`, 403, `ProtectedError`) is signal, not noise.
- **Rule 14 (new in M7):** Explicit template names must be the only resolvable lookup path — verify `response.templates[0].name`, don't assume a template renders correctly just because it renders without an error.
- **Rule 15 (new in M7):** Phase summaries (including this session's own draft/task text) must be independently re-verified against the actual codebase before being relied on, not trusted as fact.
- **Rule 16 (new in M7):** A test/verification pass is only as complete as the fixture states it exercises — populated AND empty/null states both needed for any nullable relationship; chained `default` filters are unsafe on them.
- **Rule 17 (new in M7):** Fixture cleanup in ad-hoc scripts must survive a mid-script crash (`try`/`finally`), not just the happy path.
- **Rule 18 (new in M7):** Django internal API assumptions must be version-checked — a smoke-test result that "looks coincidentally right" needs its actual return shape verified against the installed Django version, not trusted on a plausible number alone.

## 5. Metrics Delta

| Metric | Before M7 | After M7 | Delta |
|---|---|---|---|
| Total tests | 192 | 332 | +140 |
| Full-suite runtime | ~110s | ~180-185s | +~70-75s |
| `dashboard/views.py` coverage | 100% (M6) | 100% | maintained through +256 statements of new M7 view code |
| M7 service/signal/exception code coverage | N/A | 98-100% | new |
| flake8 status | clean | clean (100-char width, empirically established, not yet codified in config) | — |
| Codified rules | 9 (M5+M6) | 18 (M5+M6+M7) | +9 |
| New templates | — | 7 (`pending_employers`, `pending_jobs`, `users_list`, `user_detail`, `categories_list`, `category_form`, `category_delete_confirm`) | +7 |
| New URLs | — | 11 (under the `dashboard:` namespace) | +11 |
| New service functions | — | 7 (`approve_employer`, `reject_employer`, `suspend_user`, `reactivate_user`, `approve_job`, `reject_job`, `suspend_job`) | +7 |
| New model fields | — | 5 (`User.is_suspended/suspension_reason/suspended_at/suspended_by`, `Job.suspension_reason`) + 1 enum member (`Job.Status.SUSPENDED`) | +5 fields, +1 enum member |
| New test files | — | 4 (`test_admin_services.py`, `test_signals.py`, `test_admin_permissions.py`, `test_admin_views.py`) | +4 |

## 6. FR/NFR Traceability Matrix

| FR/NFR | Requirement | Implementation | Test |
|---|---|---|---|
| FR-052 | Admin views/manages all users | `dashboard/views.py:318` `UsersListView`, `:369` `UserDetailView` | `test_admin_views.py:66,206,306` |
| FR-053 | Admin approves/rejects employer registrations | `accounts/services.py:108,159` `approve_employer`/`reject_employer`; `dashboard/views.py:152,177` | `test_admin_services.py:40,94`; `test_admin_views.py:365` |
| FR-054 | Admin approves/rejects/suspends job postings | `jobs/services.py:65,110,164`; `dashboard/views.py:235,258`; `jobs/views.py:124` (job-detail suspend form) | `test_admin_services.py:259,295,323`; `test_admin_views.py:464,638` |
| FR-055 | Admin suspends/reactivates user accounts | `accounts/services.py:227,307`; `dashboard/views.py:387`; `accounts/signals.py:47` | `test_admin_services.py:136,208`; `test_signals.py:18`; `test_admin_views.py:552` |
| FR-056 | Admin manages job categories | `dashboard/views.py:441,453,467,483`; `dashboard/forms.py:141` | `test_admin_views.py:95,244,275,287` |
| FR-057 | Admin configures system-wide settings | ⏸ Deferred to M8/M9 | — |
| NFR-REL-03 | Transactions on multi-step writes | All 7 M7 service functions `@transaction.atomic` | Atomicity tests in `test_admin_services.py` |
| NFR-SEC-05 | RBAC at view level | `AdminRequiredMixin` on all 11 M7 URLs | `test_admin_permissions.py` (52 paths) |
| NFR-PERF-02 | Pagination on list views | 4 M7 `ListView`s, `paginate_by = 20` | Covered incidentally by pagination-preserving-filters test |
| NFR-PERF-03 | Indexed filtered columns | Reuses `Job.Meta.indexes` (M4) | `test_admin_views.py` 4 query-count-bound tests |

## 7. Deferred Work (with rationale)

- **FR-057 (system-wide settings) → M8/M9.** Distinct concern from M7's moderation focus (approvals + suspensions + category CRUD); would extend scope without proportional viva benefit right now.
- **AuditLog / ActivityLog writes → M8.** `TODO(M8)` stubs exist in both `accounts/services.py` and `jobs/services.py`, each naming the exact target function (`core.services.log_activity`) and the before/after payload shape expected.
- **Notifications on admin actions → M8.** `TODO(M8)` stubs in the same service files plus `accounts/signals.py`; the notifications app remains intentionally empty until M8, matching M6's established pattern for `notifications_context`.
- **Bulk actions (approve/reject multiple at once) → M8/M9.** No current UI or service support for multi-select moderation; each action operates on exactly one target.
- **`accounts/services.py` refactor → M9.** At 366 lines with 6 functions spanning 2 concerns (verification, moderation) — not urgent enough to risk destabilizing a fully-tested file mid-milestone; a clean split point exists whenever M9 picks it up.
- **`my_jobs.html` SUSPENDED filter → M8.** Phase 5b made the employer dashboard's `suspended_jobs` stat tile non-clickable rather than build a dedicated filtered list view prematurely; the tile is the seam M8 replaces with a real link once such a filter view exists.
- **Explicit 100-char line-length convention → M9.** Empirically consistent across 6 milestones of code (verified during Phase 7b-i by comparing flake8 output at 79 vs. 100 chars against pre-existing files), never formally written into `setup.cfg`/`pyproject.toml`.
- **Isolated test-DB smoke-test infrastructure → M9.** Current ad-hoc shell smoke tests rely on Rule 17's `try`/`finally` discipline against the dev database rather than a dedicated, disposable test database for manual verification passes.

## 8. Demo Script for Viva

| # | Action | Expected Result | Demonstrates |
|---|---|---|---|
| 1 | Log in as admin, view `/dashboard/admin/` | Platform stat tiles, pending-approvals sections now link in-app (not to Django admin) | Rule 8 — M6's `Temporary until M7` seams replaced |
| 2 | Click "Employer approvals" | `PendingEmployersListView` — list of unapproved employer registrations | FR-053 |
| 3 | Approve an employer inline | No confirmation-page navigation — approves in place, redirects back to the same queue | FR-053, inline-confirmation UX ADR |
| 4 | Reject a different employer, providing a reason in the Bootstrap-collapse panel | Employer profile deleted, success message shown | FR-053, "delete not mark-rejected" ADR |
| 5 | Click "Job approvals" | `PendingJobsListView` — jobs awaiting review | FR-054 |
| 6 | Approve one job, reject another (with reason), leave a third pending | Status transitions correctly; rejected job's employer will see the reason (next step) | FR-054 |
| 7 | Navigate to a *published* job's detail page as admin | An admin-only "Suspend this job" inline form appears — not visible on draft jobs or to non-admins | FR-054, Phase 5a scope-gap ADR |
| 8 | Suspend that job with a reason, log out, log in as its employer, view the job | Rejection/suspension reason banner visible on the employer's own job page | Phase 4b UX-gap closure |
| 9 | Log back in as admin, navigate to `/dashboard/admin/users/` | Full user list; filter by role, filter by suspension state, free-text search | FR-052 |
| 10 | Suspend a job seeker account with a reason, then attempt to log in as that account | Login fails — `authenticate()` returns `None` | FR-055, Rule 10 canonical observable-behavior check |
| 11 | Log back in as admin, reactivate that same user, then attempt their login again | Login succeeds | FR-055, Rule 10 inverse check |
| 12 | Category CRUD: create a new category, then attempt to delete a category that has jobs assigned to it | Deletion is blocked with a semantic message ("N jobs currently use this category") — not a 500 error | FR-056, Rule 13 — `ProtectedError` as correct enforcement |

## 9. What's Next (M8 handoff)

- **Rule 8 applies to M8's own work.** `TODO(M8)` stubs in `accounts/services.py`, `jobs/services.py`, and `accounts/signals.py` mark the exact wire-in points for notifications and the activity/audit log — M8 should extend these seams, not work around them or introduce a parallel logging mechanism.
- **`User.is_suspended` is now first-class**, not a proxy. `dashboard/services.py::get_admin_stats`'s `suspended_users_count` already reads the real field (Phase 5b swap) — no further migration needed on M8's side.
- **Rules 1–18 all continue to apply** — M7 introduced 9 new rules on top of M5/M6's 9, and M8 gets no grace period on any of the 18.
- **M9 refactoring candidates queued:** `accounts/services.py` split, isolated test-DB smoke-test infrastructure, explicit 100-char line-length codification in `setup.cfg`/`pyproject.toml`.
- **Query count contracts documented for M7's 4 ListViews (all bound at 9)** — M8 must not regress these; any new field added to these views' templates that requires an additional query needs its bound updated and re-verified, not silently allowed to drift.
- **The Django admin link is a deliberate, permanent secondary surface**, not a temporary one this time — unlike M6's `Temporary until M7` breadcrumbs, M7's own Django-admin link is not marked for removal by any future milestone.

---

## Word Counts

- `M7_verification_checklist.md`: ~2,470 words
- `M7_completion_summary.md`: this document

## Verification Notes

- Every FR/NFR/Rule citation in both documents was checked against the actual file content (line numbers via direct `grep -n`/`Read`, not recalled from memory or from this session's own prior summaries) — consistent with Rule 15's discipline applied to this phase's own documentation work.
- **One discrepancy flagged, not silently corrected:** the Phase 8 task brief's ADR item 8 ("Signal receiver deliberately narrower than service log") described this as "Rule 8 discipline." In this project's actual cumulative rule numbering, **Rule 8 is "honor prior-milestone seams"** — a different principle. The signal/service log-separation design is a real, sound decision (documented above as its own ADR), but it isn't an instance of any of the 18 numbered rules; I described it on its own merits rather than mis-attributing it to Rule 8.
- All 18 rules are restated in Section 4 with M7's 9 new ones marked. Rules 1–9 each have a real M7-code citation in the verification checklist — none had to be skipped.
- `python manage.py check`: clean. `python manage.py test`: 332 passing (re-confirmed before writing this document; no code was touched during Phase 8).
