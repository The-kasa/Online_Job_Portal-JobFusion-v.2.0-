# M8a — Notifications + ActivityLog + AuditLog — Verification Checklist

**Milestone:** M8a
**Date completed:** 2026-07-06
**Total FRs addressed:** 6 (FR-041, FR-042, FR-073, FR-074, FR-075, FR-076)
**FRs explicitly deferred:** 0 (all 6 targeted FRs fully delivered)
**Total NFRs touched:** NFR-REL-03, NFR-SEC-05, NFR-PERF-02, NFR-PERF-03

## Functional Requirements

### FR-041 — System sends notifications
- **Actor:** System | **Priority:** S
- **Implementation:** `notifications/services.py:31` — `notify()` (in-app row + best-effort email); `notifications/services.py:101` — `_send_notification_email()`
- **Wire-ins:** `accounts/services.py:153` (`approve_employer`), `accounts/services.py:239` (`reject_employer`), `jobs/services.py:104,166,233` (`approve_job`/`reject_job`/`suspend_job`), `accounts/signals.py:83,97` (suspend/reactivate notify, inside `on_user_suspension_state_changed`)
- **Test evidence:** `notifications/tests/test_services.py:NotifyServiceTests` (5 tests: creates row, sends email when truthy, skips when falsy, skips when no email, best-effort on failure)
- **Manual verification:** Phase 2 smoke test (locmem backend captured 1 message); Phase 3a smoke test (7 service wire-ins each fired notify + audit exactly once, verified via before/after counts); Phase 3b smoke test (signal fires notify exactly once for suspend/reactivate, no duplicate delivery — confirmed via `grep -n "notify(" accounts/services.py` showing zero occurrences in `suspend_user`/`reactivate_user`)
- **Status:** ✅

### FR-042 — In-app notification indicator (read/unread)
- **Implementation:** `notifications/models.py:6` — `Notification` (`is_read`, `read_at`, DB `CheckConstraint` at model `Meta`); `notifications/models.py:71` — `mark_read()`; `notifications/services.py:79` — `count_unread()`; `templates/includes/navbar.html:26` — bell link + badge
- **View:** `notifications/views.py` — `NotificationListView`, `MarkNotificationReadView`, `MarkAllReadView`
- **Test evidence:**
  - `notifications/tests/test_models.py:19` — `NotificationModelTests` (Rule 10 at 3 layers: `mark_read()`, idempotency, DB check constraint both directions)
  - `notifications/tests/test_views.py:73` — `NotificationListViewIntegrationTests`
  - `notifications/tests/test_navbar.py` — `NavbarBadgeTests` (3 tests)
- **Manual verification:** Phase 1 shell smoke test — `IntegrityError: CHECK constraint failed: notification_read_state_consistency` confirmed live against SQLite
- **Status:** ✅

### FR-073 — System logs key user actions
- **Implementation:** `core/services.py:37` — `log_activity()`. Wire-ins: `accounts/signals.py:113` (`log_user_login`, fires on `django.contrib.auth.signals.user_logged_in`), `accounts/views.py:36` (`RegisterView.form_valid`), `accounts/views.py:153` (`ProfileEditView.form_valid`), `accounts/views.py:275` (`ResumeUploadView.form_valid`), `jobs/views.py:175` (`JobCreateView.form_valid`), `applications/signals.py:72` (`on_application_saved`, `created=True` branch)
- **Test evidence:**
  - `core/tests/test_services.py:LogActivityServiceTests` (4 tests)
  - `core/tests/test_models.py:24` — `ActivityLogModelTests` (4 tests)
  - `accounts/tests/test_signals.py:17` — `LoginSignalTests` (4 tests)
  - `applications/tests/test_signals.py:12` — `ApplicationSubmittedActivityLogTests` (4 tests)
- **Manual verification:** Phase 5b smoke test — direct `User.objects.create_user()` produces 0 `user.register` entries (confirms view-layer, not signal-based); `Client.login()` fires exactly 1 `user.login` entry
- **Status:** ✅

### FR-074 — Admin views a user's activity log
- **Implementation:** `dashboard/views.py:641` — `UserActivityLogView`
- **Template:** `dashboard/templates/dashboard/admin/user_activity_log.html`
- **Test evidence:**
  - `dashboard/tests/test_admin_permissions.py:440` — `UserActivityLogPermissionTests` (5 states)
  - `dashboard/tests/test_admin_views.py:884` — `UserActivityLogViewPermissionEdgeTests` (bad pk → 404)
  - `dashboard/tests/test_admin_views.py:895` — `UserActivityLogViewIntegrationTests` (4 tests: Rule 14, rendering, empty state, target unread count)
- **Manual verification:** Phase 5a live rendering (2 entries seeded, both rendered; empty description/null ip_address rendered as `—` placeholders)
- **Status:** ✅

### FR-075 — System records before/after state for sensitive admin actions
- **Implementation:** `core/services.py:65` — `write_audit_log()`. Wire-ins: `accounts/services.py:160` (`approve_employer`), `accounts/services.py:219` (`reject_employer`, before deletion), `accounts/services.py:331` (`suspend_user`), `accounts/services.py:395` (`reactivate_user`), `jobs/services.py:111,173,243` (`approve_job`/`reject_job`/`suspend_job`), `dashboard/views.py:529` (`CategoryDeleteView.form_valid`, wrapped in `transaction.atomic()` with the delete itself so a `ProtectedError` rolls back both together)
- **Test evidence:**
  - `core/tests/test_services.py:56` — `WriteAuditLogServiceTests` (6 tests)
  - `core/tests/test_models.py:61` — `AuditLogModelTests` (7 tests, incl. `SET_NULL` cascade verification)
- **Manual verification:** Phase 3a — confirmed `write_audit_log` fires *before* `.delete()` in both `reject_employer` and `CategoryDeleteView` (Django sets `.pk = None` after a successful `.delete()`, verified empirically); Phase 3a — confirmed the `CategoryDeleteView` audit entry is correctly rolled back (not just left stray) when `ProtectedError` blocks the delete
- **Status:** ✅

### FR-076 — Admin views the audit trail with filtering by actor/date/action type
- **Implementation:** `dashboard/views.py:555` — `AuditLogListView` with `actor`/`action_type`/`date_from`/`date_to` GET filters, `action_type` validated against a choices whitelist, dates parsed defensively (`_parse_date` returns `None` on any `ValueError`)
- **Template:** `dashboard/templates/dashboard/admin/audit_log.html`
- **Test evidence:**
  - `dashboard/tests/test_admin_permissions.py:406` — `AuditLogListPermissionTests` (5 states)
  - `dashboard/tests/test_admin_views.py:730` — `AuditLogListViewIntegrationTests` (9 tests: Rule 14, actor filter, action_type filter valid/invalid, date_from/date_to filters, invalid date format, empty state, query bound)
- **Manual verification:** Phase 4b — malicious `?action_type=` payload confirmed silently ignored, no crash, no 500
- **Status:** ✅

## Non-Functional Requirements

### NFR-REL-03 — Transactions on multi-step writes
- All 7 M7 service functions remain `@transaction.atomic`; `write_audit_log()`/`notify()` calls execute inside those same transactions. `CategoryDeleteView.form_valid()` wraps its audit write and `.delete()` call together in `transaction.atomic()` (Phase 3a) so a blocked deletion rolls back the audit entry too.
- Test evidence: `dashboard/tests/test_admin_views.py::AuditLogListViewIntegrationTests` implicitly covers this via the delete-success/delete-blocked pair in Phase 4b/3a smoke tests (rollback verified directly in Phase 3a's live smoke test, not as an automated test — flagging this transparently: the rollback behavior itself has no dedicated `TestCase` assertion, only the manual smoke-test verification cited in FR-075 above).
- **Status:** ✅

### NFR-SEC-05 — RBAC at view level
- `AuditLogListView`, `UserActivityLogView` gate on `AdminRequiredMixin`. `NotificationListView`, `MarkNotificationReadView`, `MarkAllReadView` gate on `LoginRequiredMixin` only, scoped to the requesting user at the query level (Rule 9 scope clarification, Phase 6c).
- Test evidence: 10 role-gated Rule 9 paths (2 URLs × 5 states) + 3 LoginRequired-only URLs verified via anonymous/authenticated/cross-user-404 checks (9 additional paths) — 19 total verified paths.
- **Status:** ✅

### NFR-PERF-02 — Pagination on list views
- `NotificationListView.paginate_by = 20`; `AuditLogListView.paginate_by = 30`; `UserActivityLogView` uses a bounded 20-entry slice (`ActivityLog.objects.filter(user=self.object).order_by("-created_at")[:20]`, `DetailView` doesn't paginate).
- **Status:** ✅

### NFR-PERF-03 — Indexed fields
- `Notification`: `Index(fields=["user", "is_read"])`, `Index(fields=["created_at"])`.
- `ActivityLog`: `Index(fields=["user", "created_at"])`, `Index(fields=["action"])`, `Index(fields=["created_at"])`.
- `AuditLog`: `Index(fields=["actor", "created_at"])`, `Index(fields=["action_type"])`, `Index(fields=["created_at"])`, `Index(fields=["model_name", "object_id"])`.
- Query counts stable under scale: `notifications_context` bound 0 (anonymous) / 1 (authenticated); all 6 recalibrated M7 ListView bounds hold exactly `+1` (Phase 6a); 3 new M8a ListView bounds documented below (Phase 6c).
- **Status:** ✅

## Codified Rules Verified in M8a

### Rules 1–9 (M5, M6, M7) — inherited, one M8a citation each
- **Rule 1** (`{% comment %}` only): `dashboard/templates/dashboard/admin/audit_log.html` uses `{% comment %}...{% endcomment %}` for the before/after-state JSON rendering note.
- **Rule 2** (no reverse accessors in templates): all M8a templates iterate pre-scoped context vars (`audit_entries`, `activity_entries`, `notifications`) built in the view, never `user.notifications.all` directly in a template.
- **Rule 3** (annotate + explicit order_by): not applicable to any M8a queryset — none use `.annotate()`.
- **Rule 4** (verify by consequence): Phase 3a's `Model.delete()` sets `.pk = None` finding was verified empirically (`c.pk` printed before/after `.delete()`), not assumed.
- **Rule 5** (factory unique-suffix discipline): every M8a test seeding multiple users passes an explicit unique username (e.g. `make_seeker("navbar_other_seeker")`).
- **Rule 6** (assertNumQueries bounds): see Query Count Contracts below; refined twice in M8a (see Rule 6 entry).
- **Rule 7** (`test_func` branch coverage): not directly applicable — M8a's new admin views reuse M7's existing `AdminRequiredMixin`, already at 100% branch coverage.
- **Rule 8** (honor prior-milestone seams): Phase 5b's B6 wiring extended the pre-existing M5 TODO stub in `applications/signals.py:72` rather than wiring fresh in the view — see ADR 10.
- **Rule 9** (codebase security precedence): see Rule 9 scope-clarification entry below.

### Rule 10 (paired-flag invariants) — REFINED IN M8a
- **Original (M7):** state transitions requiring 2+ atomic flag flips tested via observable behavior (`authenticate()` for suspension).
- **M8a extension:** verified at **3 layers** for `Notification.is_read` + `read_at`:
  - Application layer: `mark_read()` (`notifications/models.py:71`) and `MarkAllReadView`'s bulk `.update()` both set both fields together.
  - DB layer: `CheckConstraint` on `Notification.Meta` rejects either inconsistent direction.
  - Test layer: `notifications/tests/test_models.py::NotificationModelTests::test_db_check_constraint_rejects_is_read_true_read_at_none` and `..._is_read_false_read_at_set` — both verified to raise `IntegrityError`.

### Rule 11 (verify existence before Write) — M8a EVIDENCE
- Phase 2: confirmed `core/services.py` and `notifications/services.py` were both absent before creating them (`ls` check, not assumption).
- Phase 6a: `core/tests.py → core/tests/` migration preserved `SkillModelTests` verbatim after Exception 2 fired and a confirmation was obtained before proceeding — contrast M7's Phase 2 overwrite mistake.

### Rule 12 (avoid semantic overloading) — M8a EVIDENCE
- `ActivityLog` vs `AuditLog`: distinct models, distinct service functions (`log_activity` vs `write_audit_log`), never merged despite structural similarity (both are "a log entry about something that happened").
- `reactivate` added as its own `AuditLog.action_type` rather than forced into `update` — preserves FR-076 filter granularity (see docs/08 update).

### Rule 13 (diagnose before fixing) — M8a EVIDENCE
- Phase 6c: the `date_from`/`date_to` coverage gap on `AuditLogListView` was diagnosed as a real, closeable gap (never-exercised filter branches), not padding — closed with 3 targeted tests rather than accepted as "good enough" at >90%.

### Rule 14 (explicit template names must be only lookup path) — REFINED IN M8a
- **Original (M7):** verify `response.templates[0].name` equals the explicit template; fallback absent.
- **M8a corollary (Phase 4b):** Django's implicit fallback for a `ListView`/`DetailView` derives from the **model's** app_label, not the view's. A cross-app view (view in `dashboard/`, model in `core/`) risks collision at the *model's* app boundary, not the view's. Mitigation: build the highest-risk template first (`audit_log.html`, Phase 5a), verify both the model's app AND the view's app for a stray fallback template.
- Evidence: `dashboard/tests/test_admin_views.py::AuditLogListViewIntegrationTests::test_rule_14_explicit_template_resolves` confirms `core/auditlog_list.html` (the model-app fallback) is absent from `response.templates`, not just `dashboard/...`.

### Rule 15 (delivery receipts, not intent statements) — REFINED MULTIPLE TIMES IN M8a
- Phase 4b: `STATUS_COLOR` gap (a prior milestone's plan claimed a dict extension that was never delivered) — actually an M7-era finding, but the *discipline* of catching it was reapplied throughout M8a's own phase transitions.
- Phase 5a: 5 real convention deviations caught between the task prompt's sketches and the actual codebase (`form-select`→`form-control`, `bg-*-subtle`→`text-bg-*`, unnecessary wrapping containers, in-template `request.GET` reconstruction→view-provided `querystring`, and syntactically broken markup in several sketches).
- Phase 5b: an emoji bell icon sketch directly contradicted Phase 5a's own explicit "NO emojis" instruction — same milestone, later phase contradicting an earlier one.
- Phase 6a: `test_no_queries_triggered` had silently rotted — it called `notifications_context(request=None)`, which passed under the old stub (`return {"unread_notifications_count": 0}` never touched `request`) but would crash against the real implementation.
- **Corollary codified (Phase 6c):** a later phase's instructions can contradict an earlier phase's design rules within the *same* milestone — the earlier rule wins by default unless explicitly re-decided.
- **Refinement codified (Phase 6a):** stub-era tests that pass without exercising their parameters can silently rot; wiring a stub to real code requires verifying the test actually invokes it meaningfully.

### Rule 16 (fixture-shape coverage) — LAYERED IN M8a
- **Model layer:** `Notification.related_url` blank-by-default, `AuditLog.actor` `None` (`SET_NULL`), `ActivityLog.description`/`ip_address` blank/null-by-default — all tested in `core/tests/test_models.py` and `notifications/tests/test_models.py`.
- **Template layer:** empty states rendered for an empty inbox, zero audit entries, zero activity entries; a null `actor` renders `"[deleted admin]"` (not a crash); a null `ip_address` renders `"—"`.
- **View integration:** cross-user query scoping returns 404 (not 403) for `MarkNotificationReadView`; `MarkAllReadView`'s bulk update never touches another user's rows.

### Rule 17 (fixture cleanup discipline) — COROLLARY IN M8a
- Phase 2's corollary: ad-hoc smoke-test cleanup must be scoped to *only what the script itself created* (tracked via explicit PK capture), never "delete everything matching a filter" — the latter risks destroying real dev-DB data, the exact reverse failure mode of M7's orphaned-fixture problem.
- Applied throughout every Phase 2–5b smoke test in this milestone.

### Rule 18 (Django-version-aware API assumptions) — M8a EVIDENCE
- Phase 5a: `setup_test_environment()`/`teardown_test_environment()` used to enable the template-rendered signal outside a `TestCase` (confirmed the M6-documented shell/`Client()` caveat — empty `response.templates` — applies identically to this Django version, and confirmed the workaround).
- Phase 5b: `Client.login()`/`force_login()`'s internal fake `HttpRequest()` has an empty `.META` dict (verified by reading Django's actual `test/client.py` source, not assumed), explaining why `ip_address` is `None` in test-triggered logins but populated in real HTTP requests.

## Rule 6 (assertNumQueries bounds) — REFINED IN M8a
- **Scope clarification (M7, reaffirmed):** single-object mutation services don't need scale bounds.
- **M8a refinement (Phase 5b, reaffirmed in Phase 6a/6c):** `assertNumQueries` measures a *scope*, not a whole request lifecycle. Queries fired during test *setup* (`client.login()`, fixture creation via factories, a signal fired by creating a fixture object) don't count against an assertion that only wraps a later, separate request.

## Rule 9 (RBAC codebase security precedence) — SCOPE CLARIFIED IN M8a
- **Phase 6c clarification:** the 5-state role matrix (seeker/employer/admin/superuser-without-role/anonymous) applies to URLs gated by a role mixin (`AdminRequiredMixin`, etc.). URLs gated only by `LoginRequiredMixin` have a different, equally rigorous authorization model: (a) anonymous → redirect, (b) any authenticated user → success (no role check to bypass), (c) cross-user access scoped at the query level → 404. Forcing the 5-state matrix onto `LoginRequiredMixin`-only URLs is test theater — there is no role check to prove absent.

## Coverage Summary

| App/File | Coverage | Notes |
|---|---|---|
| `notifications/models.py` | 100% | M8a new |
| `notifications/services.py` | 100% | M8a new |
| `notifications/views.py` | 100% | M8a new |
| `accounts/signals.py` | 100% | M8a extension (login receiver) |
| `core/models.py` | 98% | 1 miss: `Skill.__str__`, pre-M8a code, outside ActivityLog/AuditLog scope |
| `core/services.py` | 100% | M8a new |
| `dashboard/context_processors.py` | 100% | M8a Phase 3b swap |
| `dashboard/views.py` | 100% | M8a extensions (`AuditLogListView`, `UserActivityLogView`, `CategoryDeleteView` audit wire-in) |
| `applications/signals.py` | 89% | 2 lines: `on_interview_saved`'s `created=True` branch — pre-existing M5 code, untouched by M8a's Phase 5b B6 scope (which only wired `on_application_saved`) |

## Test Suite Summary

| Metric | Before M8a | After M8a | Delta |
|---|---|---|---|
| Total tests | 332 | 426 | +94 |
| Runtime | ~180–185s | ~210s | +~25–30s |
| New M8a code coverage | N/A | 100% (services, views); 98–100% (models) | new |
| flake8 status | clean | clean (100-char width) | — |
| Codified rules | 18 | 18 | 0 new; 8 refined/extended |
| New templates | — | 5 (`audit_log.html`, `user_activity_log.html`, `notifications/list.html`, `notifications/_pagination.html`, navbar edit) | +5 |
| New URLs | — | 5 (3 `notifications:`, 2 `dashboard:admin_*`) | +5 |
| New service functions | — | 4 (`notify`, `count_unread`, `log_activity`, `write_audit_log`) | +4 |
| New models | — | 3 (`Notification`, `ActivityLog`, `AuditLog`) | +3 |
| New signal receivers | — | 1 (`log_user_login`) | +1 |

## Query Count Contracts

| View | Bound | Breakdown |
|---|---|---|
| `NotificationListView` | 8 | session + auth user + pagination COUNT + `notifications_context` count_unread + paginated slice + 3-query session-save trio |
| `AuditLogListView` | 11 | session + auth user + pagination COUNT + `notifications_context` + `admin_workload_context` (2 counts) + `admin_list` dropdown query + paginated slice (select_related actor) + 3-query session-save trio |
| `notifications_context` (anonymous) | 0 | short-circuit, no ORM access |
| `notifications_context` (authenticated) | 1 | indexed `COUNT` via `(user, is_read)` composite index |

(`UserActivityLogView` has no dedicated `assertNumQueries` test — a `DetailView` with a bounded 20-entry slice, not a scale-sensitive list; consistent with Rule 6's scope.)

## Rule 9 Path Coverage

| URL Group | URLs | Rule 9 Type | Paths |
|---|---|---|---|
| Admin URLs (role-gated) | 2 (`admin_audit_log`, `admin_user_activity`) | 5-state matrix | 10 |
| User URLs (LoginRequired-only) | 3 (`notifications:list`, `:read`, `:read_all`) | anonymous / authenticated / cross-user-404 | 9 |
| **Total verified paths** | **5** | | **19** |

Not the originally-estimated 25 — LoginRequired-only URLs use a 3-check model, not the 5-state role matrix (Rule 9 scope clarification, Phase 6c).

## Deferred to Future Milestones

- **Interview scheduling notifications** — `applications/signals.py::on_interview_saved`'s `created=True` `TODO(M8)` stub is pre-existing M5 code, deliberately untouched (Phase 5b's B6 scope was `application.submitted` only). M8b/M9 candidate.
- **Pre-existing `Skill.__str__` coverage gap** — 1 uncovered line in `core/models.py`, pre-M8a code, never exercised by the preserved `SkillModelTests`. M9 hardening candidate.
- **Notification preferences UI** — user opt-in/opt-out per type. Out of M8a scope (all users receive all types).
- **Async email delivery** — M8a sends synchronously via `send_mail` with `fail_silently`-style try/except. Async task queue is an M9 concern.
- **HTML email templates** — plain-text body only in M8a. M9/M10 polish.
- **`accounts/services.py` at 400+ lines** — deferred to M9 refactor (documented in M7).
- **Isolated smoke-test DB infrastructure** — deferred to M9.

## Sign-Off

Verified against `docs/02_functional_requirements.md`, `docs/03_non_functional_requirements.md`, `docs/05_mvp_scope.md`, `docs/07_architecture.md`, `docs/08_database_design.md` (updated in this phase), and `docs/milestones/M5_completion_summary.md`/`M6_completion_summary.md`/`M7_completion_summary.md`.

Ready for M8b (SavedJob + Chart.js + Reporting).
