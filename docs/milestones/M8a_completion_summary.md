# M8a — Notifications + ActivityLog + AuditLog — Completion Summary

**Milestone:** M8a (Notifications, Activity Log, Audit Log — cross-cutting infrastructure)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 7 (this document), single continuous session, 2026-07-06
**Framework:** Django 5.2 (LTS), PostgreSQL-ready (SQLite dev)

---

## 1. What Was Built

M8a gives the platform three pieces of infrastructure that every advanced feature from here on depends on: a real notification system (in-app inbox with a read/unread bell badge in the navbar, plus best-effort email delivery), a user activity log (so an admin can see what a specific user has been doing — logging in, registering, updating their profile, uploading a resume, posting a job, submitting an application), and an admin audit trail (a before/after record of every moderation action — approvals, rejections, suspensions, reactivations, category deletions — filterable by admin, action type, and date range). Nine separate M7-and-earlier "TODO: wire this up in M8" placeholders across five files were replaced with real, tested code. The navbar gained a live notification bell. Two new admin pages let an administrator review the full audit trail and drill into any single user's activity history.

## 2. Architecture Decisions

### Decision: docs/08's schema wins over every prompt sketch
- **Context:** the task brief's own model sketches (for `Notification`, `ActivityLog`, `AuditLog`) were richer than the pre-existing `docs/08_database_design.md` spec — adding a `GenericForeignKey` target, a `metadata` JSONField, and a `target_repr` field nowhere mentioned in the design doc.
- **Options considered:** (1) build the richer sketch, since it offers more flexibility; (2) follow `docs/08`'s simpler spec exactly (`model_name` + `object_id` plain fields, no `GenericForeignKey`).
- **Choice:** (2).
- **Rationale:** `docs/08` is the project's authoritative schema doc, and its plain-field design matches this codebase's actual conventions — `GenericForeignKey`/`ContentType` generic relations are used **nowhere** else in seven milestones of code, so introducing one now for M8a alone would be a novel pattern with a single consumer. The plain `model_name`/`object_id` pair also turned out to be more resilient: it survives a target's deletion cleanly (no cascade to manage), which a real `GenericForeignKey` FK would not.
- **Consequence / trade-off:** `AuditLog` entries cannot be dereferenced back to their target object via the ORM — a consumer that needs the actual `Job`/`User`/etc. must look it up separately by `(model_name, object_id)`. Acceptable: `before_state`/`after_state` already carry enough context for FR-076's admin viewer.

### Decision: `Notification.read_at` alongside `is_read`, enforced at 3 layers
- **Context:** `docs/08` only specifies `is_read` (bool); Rule 10 (established in M7, "paired-flag invariants tested via observable behavior") argues for a companion timestamp.
- **Options considered:** (1) stay literal to `docs/08`, `is_read` only; (2) add `read_at`, matching the `User.is_suspended`/`suspended_at` precedent from M7.
- **Choice:** (2), plus a DB-level `CheckConstraint` enforcing `(is_read=False AND read_at IS NULL) OR (is_read=True AND read_at IS NOT NULL)` — an addition beyond even the prompt's own sketch, since `docs/08` neither specifies nor forbids a constraint here.
- **Rationale:** a bare `is_read` boolean answers "has this been seen" but not "when" — useful for future features (e.g., "unread for 7+ days" digest emails). The DB constraint means the invariant holds even if some future code path bypasses `mark_read()` entirely; verified live (`IntegrityError` raised on both violation directions).
- **Consequence / trade-off:** one extra migration field and one extra constraint to maintain — negligible cost for a guarantee that now holds at 3 independent layers (application, database, test).

### Decision: signal-based notification for suspend/reactivate; service-based for everything else
- **Context:** both `accounts/services.py`'s `suspend_user`/`reactivate_user` AND `accounts/signals.py`'s `on_user_suspension_state_changed` had their own, independent `notify()` TODO stubs for the identical events — wiring both would fire two notifications per suspension.
- **Options considered:** (1) wire `notify()` in the service (full context — actor, reason — available); (2) wire it in the signal only, leaving the service's stub as an explanatory comment.
- **Choice:** (2).
- **Rationale:** the signal module's own docstring already framed itself as "the M8 integration point for notifications" — that was its stated *raison d'être* since M7. Firing from the signal also means the notification fires for *any* future code path that flips `is_suspended`, not just this one service function (matching Rule 8's "use the general seam, not a specific one," which the same milestone's Phase 5b login-logging decision independently arrived at too).
- **Consequence / trade-off:** the service's own `notify()` TODO comment is now a permanent pointer to the signal, not a real call — a maintainer skimming `suspend_user` alone would need to know to look at `accounts/signals.py` for the notification half of the picture. Documented inline to mitigate.

### Decision: `reject_employer`'s in-app notification is an accepted transaction-scoped no-op
- **Context:** `notify()` writes a `Notification` row for the employer being rejected, but `reject_employer()` then calls `user.delete()`, which cascades (`Notification.user` is `on_delete=CASCADE`) and removes that very row — all within the same `@transaction.atomic` block.
- **Options considered:** (1) accept it — the email half of `notify()` still fires and persists, and an in-app notification for a deleted account is meaningless anyway (the recipient can never log in to see it); (2) refactor `notify()` to support an email-only mode for this one caller.
- **Choice:** (1).
- **Rationale:** the only channel that matters when an account is being deleted is the one that survives the account's deletion — email. Building a whole new delivery mode for a single caller would be premature abstraction for a case that's genuinely harmless (the transaction commits cleanly either way; the in-app row simply never durably exists from any external observer's perspective).
- **Consequence / trade-off:** a future maintainer reading `reject_employer` might reasonably wonder why the in-app write "does nothing" — mitigated with an explicit inline comment at the `notify()` call site explaining the cascade and warning against "helpfully" removing the call.

### Decision: `AuditLog.actor` is `SET_NULL`; audit records outlive their actors
- **Context:** `docs/08`'s own Relationship Rationale section already specified this — the one FK in the whole schema deliberately allowed to become orphaned by design.
- **Options considered:** none seriously — this was `docs/08`'s explicit, pre-existing decision, not an M8a judgment call.
- **Choice:** `on_delete=models.SET_NULL, null=True`.
- **Rationale:** an audit trail exists precisely so accountability survives longer than the account that incurred it — if an admin's account is later deleted, the record of what they did must not disappear with them.
- **Consequence / trade-off:** `AuditLog.__str__` must handle a `None` actor gracefully (renders `"[deleted admin]"`) — verified directly by both deleting a real actor mid-test and by constructing a null-actor entry from scratch.

### Decision: `AuditLog.action_type` uses `docs/08`'s 6 generic categories, plus one additive `reactivate`
- **Context:** `docs/08` specifies `create/update/delete/approve/reject/suspend` — generic categories meant to combine with `model_name` for full meaning (`suspend` + `User` = suspended a user). None of the 6 covers `reactivate_user` (FR-055) without losing meaning.
- **Options considered:** (1) force `reactivate_user` into `update`; (2) add `reactivate` as a 7th, additive category.
- **Choice:** (2), with `docs/08_database_design.md` itself updated in Phase 7 to include it as the authoritative record.
- **Rationale:** FR-076 requires filtering "by action type" — collapsing a genuinely distinct, filterable event (`reactivate`) into the same generic bucket as every other kind of "update" (e.g., editing a job's description) would make that filter useless for anyone trying to find reactivation events specifically. Rule 12's "distinct events, distinct representations" principle applies at the enum-choice level, not just the model level.
- **Consequence / trade-off:** none of note — this is a strictly additive schema change, and the doc is now caught up to the code (rather than the code silently diverging from a doc nobody updated).

### Decision: `job.posted` fires at draft creation, not at submission for review
- **Context:** `JobCreateView` saves new jobs in `DRAFT` status; the activity log entry fires there, not later when the employer submits the job for admin review (`JobSubmitForReviewView`).
- **Options considered:** (1) log at draft creation (where the wire-in was explicitly requested); (2) log at submission-for-review instead, since that's arguably the more meaningful "job posted" moment.
- **Choice:** (1), as explicitly specified, with the semantic nuance flagged rather than silently reinterpreted.
- **Rationale:** `ActivityLog.ACTION_CHOICES` has no separate "submitted for review" entry, and the state transition itself (`DRAFT` → `PENDING_APPROVAL`) is already captured by the audit trail once an admin approves or rejects it. Logging at creation answers "when did this employer start building a job listing," a legitimate activity-log question in its own right.
- **Consequence / trade-off:** a job that's created as a draft and never submitted still shows up in the employer's activity log as "job.posted" — technically accurate to the action taken (the `Job` row was created), even though "posted" colloquially implies visibility. Noted for any future M9 audit of the label's precision.

### Decision: login logging via the `user_logged_in` signal, not a view
- **Context:** the codebase has exactly one registration view but the auth framework provides multiple paths to a successful login (form login, "remember me," any future auto-login flow).
- **Options considered:** (1) wire `log_activity()` into `CustomLoginView.form_valid()`; (2) wire it into a new `django.contrib.auth.signals.user_logged_in` receiver.
- **Choice:** (2).
- **Rationale:** Rule 8's "use the general seam, not a specific one" — a signal-based receiver captures every login path this codebase has today and every one it might add later, without needing a second wire-in when a new login path appears.
- **Consequence / trade-off:** `ip_address` is `None` whenever the signal fires from a test's `Client.login()`/`force_login()` (their internal fake `HttpRequest()` has an empty `.META`) — verified directly by reading Django's own `test/client.py` source, not assumed. A real HTTP login populates it normally.

### Decision: `application.submitted` logging wired into the pre-existing M5 signal stub, no `ip_address`
- **Context:** `ApplyToJobView.form_valid()` calls `submit_application()` — a service, not a direct save — but `applications/signals.py::on_application_saved`'s `created=True` branch already had a dedicated, pre-existing `TODO(M8)` stub for exactly this event, with no `ip_address` parameter (signals have no request context, by the file's own long-standing design note).
- **Options considered:** (1) wire fresh in the view, gaining `ip_address` but leaving the marked M5 seam unwired; (2) honor the pre-existing seam, accepting no `ip_address` for this one event type.
- **Choice:** (2).
- **Rationale:** Rule 8 — a prior milestone's marked extension point is a contract, not a suggestion. Wiring fresh in the view would create two competing answers to "where does application-submission logging happen," and would silently orphan the M5-era stub.
- **Consequence / trade-off:** `application.submitted` `ActivityLog` entries never have an `ip_address`, unlike `user.login`'s entries (which do, outside test contexts). An accepted, minor asymmetry — flagged explicitly via a code comment and this ADR rather than left implicit.

### Decision: navbar bell as a plain text "Notifications" link, not an emoji
- **Context:** the task brief's own Part A sketch proposed a 🔔 emoji bell icon — directly contradicting an earlier standing instruction from the same milestone ("NO emojis, NO gradient purple hero, NO AI look," established in Phase 5a).
- **Options considered:** (1) follow the emoji sketch; (2) follow the earlier standing instruction and match the navbar's actual, zero-icon convention.
- **Choice:** (2).
- **Rationale:** the navbar has no icon library and no emoji anywhere (confirmed via repo-wide grep) — introducing one emoji for one link would be an unexplained, one-off deviation. A later phase's instruction contradicting an earlier phase's explicit rule, within the same milestone, doesn't automatically override it (this exact situation was codified as a Rule 15 corollary once it recurred).
- **Consequence / trade-off:** the badge count uses the same inline `<span class="badge text-bg-danger ms-1">` pattern already established for the admin pending-approvals badge — no new visual idiom introduced at all.

### Decision: `NotificationListView` and friends have no role gate — any authenticated user manages their own inbox
- **Context:** unlike M7's admin-only views, notifications belong to whoever receives them — there's no "admin-only" or "employer-only" notification inbox.
- **Options considered:** (1) apply a role mixin anyway, for consistency with M7's pattern; (2) use `LoginRequiredMixin` only, scoping ownership at the query level (`Notification.objects.filter(user=self.request.user)`, `get_object_or_404(..., user=request.user)`).
- **Choice:** (2).
- **Rationale:** a role mixin would be meaningless here — every role's users need their own inbox. The actual authorization concern is "can this user see/act on *this specific* notification," which is a per-object, query-level question, not a per-role one. This surfaced a genuine Rule 9 scope gap: the 5-state role matrix simply doesn't apply to `LoginRequiredMixin`-only views, and forcing it would be test theater.
- **Consequence / trade-off:** cross-user access attempts return **404**, not 403 — consistent with the existing Phase 4a precedent (authorization failure looks like "this resource doesn't exist," not "you're forbidden," so a user can't even confirm another user's notification IDs exist).

## 3. Bugs Caught (and Why That Matters)

**Notable outcome: M8a caught 11 events across 8 sub-phases** — comparable to M7's 11. Both milestones share the same underlying cause: they modify existing scaffolding at every layer (schema, pre-existing service files, pre-existing signal files, cross-app view integrations) rather than adding one self-contained new app, so there's simply more surface area for a stale assumption to be wrong.

1. **Django's `Model.delete()` sets `.pk` to `None`** (Phase 3a)
   - *How discovered:* the task brief's own design note for `CategoryDeleteView` claimed "the object still has `.pk` in memory even though the row is gone" — verified empirically with a throwaway shell script (`create → capture pk → delete → print pk`) rather than trusted at face value.
   - *Root cause:* a plausible-sounding but factually wrong claim about Django's delete behavior; `Model.delete()` does clear `.pk` after a successful call.
   - *Fix:* capture `object_id`/`model_name` (via `write_audit_log(target=...)`) **before** the delete, wrapped in the same `transaction.atomic()` block as the delete itself, so a blocked `ProtectedError` rolls back the audit write too.
   - *Lesson:* a design note in a task brief is a claim, not a fact — Rule 15 applies to framework-behavior assertions just as much as to codebase-convention assertions.

2. **`reject_employer`'s in-app notification is a transaction-scoped no-op** (Phase 3a)
   - *How discovered:* a smoke test tracking `Notification.objects.count()` before/after the call showed a delta of 0, despite the email printing correctly to the console backend.
   - *Root cause:* `notify()` writes a `Notification` row for the user being rejected, then `reject_employer()` calls `user.delete()`, which cascades and removes that row — all inside one transaction, so the row never durably exists from an external observer's viewpoint.
   - *Fix:* accepted as a deliberate consequence (see ADR above) rather than engineered around, with an explicit code comment warning future maintainers not to "helpfully" remove the call.
   - *Lesson:* "the function was called" isn't the same claim as "the side effect persisted" — a smoke test that checks the actual row count, not just that a function executed without raising, caught a real, non-obvious behavior.

3. **`STATUS_COLOR` gap and 5 Bootstrap-convention deviations** (Phase 4b/5a)
   - *How discovered:* live rendering checks (Phase 4b) and a direct convention audit against every M5/M6/M7 template (Phase 5a) before writing any new template.
   - *Root cause:* the task brief's own template sketches used modern Bootstrap 5 idioms (`form-select`, `bg-*-subtle`/`text-*-emphasis` badge pairs, wrapping `<div class="container">`s, in-template `request.GET` reconstruction) that this codebase has never actually used — a systematic bias toward "idealized" patterns over the codebase's real, settled conventions.
   - *Fix:* every new template matched the established convention exactly (`form-control`, plain `text-bg-*` badges, no extra containers, view-provided `querystring`).
   - *Lesson:* codified as a Rule 15 corollary — task-brief template sketches are a *description of intent*, not a source of truth for conventions; the actual codebase always wins.

4. **Emoji bell contradicts an earlier standing instruction** (Phase 5b)
   - *How discovered:* re-reading Phase 5a's own discipline list before writing the navbar edit, and cross-checking the actual navbar/template code for any icon precedent (found none).
   - *Root cause:* Phase 5b's own sketch proposed a 🔔 emoji, directly contradicting Phase 5a's explicit "NO emojis" instruction — a later phase within the *same milestone* silently drifting from an earlier one's rule.
   - *Fix:* plain text `"Notifications"` link, matching the navbar's actual zero-icon convention.
   - *Lesson:* codified as a Rule 15 corollary — a later phase's instructions are themselves subject to Rule 15 discipline; an earlier rule wins by default unless explicitly re-decided, even within one milestone.

5. **`test_no_queries_triggered` had silently rotted since M6** (Phase 6a)
   - *How discovered:* the test failed with an `AttributeError`-class **ERROR** (not a simple assertion failure) once `notifications_context` became real.
   - *Root cause:* the test called `notifications_context(request=None)` — which passed fine against the old M6/M7 stub (`return {"unread_notifications_count": 0}`, which never touched `request` at all), but crashes against the real implementation's `request.user` access. The test had never actually exercised its own parameter.
   - *Fix:* rewritten as two tests using a proper `RequestFactory`-built request with a real `.user` attribute (`AnonymousUser` / a real user), per the resolved Phase 3b split.
   - *Lesson:* codified as a Rule 15 refinement — a stub-era test that passes without exercising its parameters can rot silently; wiring a stub to real code requires verifying the test actually invokes the real code path meaningfully, not just that it currently returns green.

6. **Stale docstrings on non-failing tests** (Phase 6a)
   - *How discovered:* while fixing the 8 known failures, two *passing* tests in the same file (`test_returns_zero_for_seeker`, `test_returns_zero_for_admin`) still carried "Stub — always 0 in M6" docstrings — now factually wrong (the count is real; it's coincidentally 0 because the fresh test user has no notifications yet).
   - *Root cause:* the same class of drift as #5, just non-fatal — a docstring describing intent that the code no longer matches, on a test that still happens to pass.
   - *Fix:* corrected both docstrings in the same pass, since Rule 15 discipline doesn't stop at failing tests.
   - *Lesson:* a green test suite doesn't guarantee accurate documentation — docstrings are claims too.

7. **`date_from`/`date_to` filter branches on `AuditLogListView` were never exercised** (Phase 6c)
   - *How discovered:* a coverage report after Phase 6c's initial test pass showed `dashboard/views.py` at 91% in one particular (incomplete) test-selection run, with the two date-parsing lines specifically flagged as uncovered.
   - *Root cause:* the Phase 6c test suite covered the `actor` and `action_type` filters but never wrote a test for the date-range filters at all — a genuine gap, not a false positive.
   - *Fix:* 3 targeted tests added (`date_from` excludes earlier entries, `date_to` excludes later entries, invalid date format is silently ignored) rather than accepting the number as "good enough."
   - *Lesson:* Rule 13 applied to coverage reports specifically — an uncovered branch is a diagnostic signal demanding investigation, not something to pad around or wave away once the aggregate percentage clears a threshold.

8. **Duplicate test method caught by flake8, not by test failure** (Phase 6c)
   - *How discovered:* `flake8`'s F811 (redefinition of unused name) flagged two identically-named `test_anonymous_redirected_to_login` methods in the same class — an editing mistake I introduced myself.
   - *Root cause:* an `Edit` tool call landed content in a way that duplicated a method definition; Python silently allows this (the second definition simply overwrites the first at class-body-execution time), so the test suite itself never would have surfaced it as a failure — only a linter catches dead/duplicate code like this.
   - *Fix:* removed the redundant second copy.
   - *Lesson:* `flake8` isn't just a style gate — F-series checks (unused imports, redefinitions) catch a class of authoring mistake that a green test run cannot, because Python doesn't error on method redefinition.

9. **Django's `ListView`/`DetailView` fallback template derives from the model's app, not the view's** (Phase 4b)
   - *How discovered:* a live smoke test of `AuditLogListView` (view lives in `dashboard/`, model is `core.AuditLog`) showed the fallback template name in the raised `TemplateDoesNotExist` exception as `core/auditlog_list.html`, not `dashboard/auditlog_list.html`.
   - *Root cause:* Django's `MultipleObjectTemplateResponseMixin.get_template_names()` derives its implicit fallback from `self.object_list.model._meta.app_label` — the model's app, not the view's own app. A cross-app view (view in one app, model in another) has its Rule 14 fallback risk sitting in an unexpected location.
   - *Fix:* no code fix needed — this was a discovery that refined Rule 14's own verification discipline. Documented as a corollary and applied in Phase 5a: `audit_log.html` was created *first*, specifically to close this risk, and every Rule 14 test now checks the fallback in the *model's* app, not just the view's.
   - *Lesson:* Rule 14 itself needed refining once a genuinely cross-app view existed — M7's admin views were all same-app (view and model both in `dashboard`/`accounts`/`jobs`), so this exact risk shape never arose until M8a's `core`-model, `dashboard`-view pairing.

10. **Registration requires a genuinely unique fixture username per test** (Phase 3a)
    - *How discovered:* a smoke test creating multiple test users in one script hit a `UNIQUE constraint` failure using the factories' fixed-default usernames across sequential calls.
    - *Root cause:* the same Rule 5 class of issue established in M7 — factory defaults collide across multiple calls in one script unless each call passes an explicit unique name.
    - *Fix:* every M8a smoke test and automated test passes explicit unique usernames (e.g., `make_seeker("navbar_other_seeker")`) rather than relying on defaults.
    - *Lesson:* Rule 5 discipline doesn't get easier to forget just because it's well-established — every new phase's smoke test needs the same discipline reapplied from scratch.

11. **Two competing `notify()` TODO stubs for the same suspension event** (Phase 0/3b)
    - *How discovered:* Phase 0's full-inventory audit of every `TODO(M8)` stub (going beyond the task brief's own incomplete list, which missed `applications/services.py` and `applications/signals.py` entirely) found that both `accounts/services.py`'s `suspend_user`/`reactivate_user` AND `accounts/signals.py`'s suspension receiver had independent `notify()` stubs for the identical events.
    - *Root cause:* two different M7-era authors (or the same author at different times) each marked their own file as "the" integration point for the same notification, without either file's comment acknowledging the other.
    - *Fix:* resolved via explicit user decision (signal-only) rather than silently picking one; the service's stub became a comment pointing at the signal.
    - *Lesson:* a full-repository grep for a class of TODO marker, done once at the start of a milestone, surfaces conflicts that a file-by-file reading approach would miss — Phase 0's inventory was more thorough than the task brief's own list, and that thoroughness is what caught this.

## 4. Codified Project Rules (cumulative, all 18)

- **Rule 1:** `{% comment %}...{% endcomment %}` only — never `{# ... #}` for a multi-line comment in any Django template.
- **Rule 2:** reverse accessors in templates are forbidden; anything needing "the current X" must be pre-scoped in the view/service.
- **Rule 3:** any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit `.order_by(...)`.
- **Rule 4:** verify by consequence — when an operation's success depends on a specific fact, verify that fact empirically rather than trust a plausible-sounding claim.
- **Rule 5:** factory defaults must avoid silent UNIQUE collisions — explicit unique-field arguments across every call in one test/script.
- **Rule 6 (refined in M8a):** `assertNumQueries` bounds assert stability-under-scale within a specific measured *scope* — queries fired during test setup (login, fixture creation, a signal fired by fixture creation) don't count against a later, separately-wrapped assertion. Does not apply to single-object mutation services.
- **Rule 7:** every branch in every `test_func()` must be exercised by a test.
- **Rule 8:** honor a prior milestone's (or an earlier phase's) marked seam/extension point rather than working around it.
- **Rule 9 (scope-clarified in M8a):** the 5-state role matrix applies to role-mixin-gated URLs. `LoginRequiredMixin`-only URLs get a different, equally rigorous model: anonymous → redirect, any authenticated user → success, cross-user access → 404 at the query level.
- **Rule 10 (extended in M8a):** paired-flag invariants verified via observable behavior, now demonstrated at 3 layers simultaneously (application, database constraint, test) for `Notification.is_read`/`read_at`.
- **Rule 11:** verify a file's existing content before any full-file `Write`, even when adding something new — extends to file/directory restructuring (test-package migrations).
- **Rule 12:** avoid semantic overloading — distinct events get distinct models/functions/enum values, even under structural-similarity pressure to merge them.
- **Rule 13:** diagnose before fixing — a failing assertion or a coverage gap is signal demanding investigation, not noise to route around; applied explicitly to coverage-report gap analysis in M8a.
- **Rule 14 (corollary added in M8a):** explicit template names must be the only resolvable lookup path; the implicit fallback for a `ListView`/`DetailView` derives from the *model's* app_label, not the view's — cross-app views must check the fallback in the model's app specifically.
- **Rule 15 (refined and given a corollary in M8a):** phase summaries, task-brief sketches, and even *earlier rules within the same milestone* must be independently re-verified before being relied on; a later phase's instructions do not automatically override an earlier phase's explicit rule. Stub-era tests that pass without exercising their parameters can silently rot.
- **Rule 16:** nullable relationships and empty/blank fixture states require both populated- and empty-state test coverage, at both the model and template layers.
- **Rule 17 (corollary added in M8a):** ad-hoc smoke-test cleanup must be scoped to exactly what the script itself created (tracked via explicit PK capture), never a blanket filter-delete — the latter risks destroying real dev-DB data.
- **Rule 18:** Django internal API behavior must be verified against the actual installed version/source, not assumed from general knowledge — applied to `Model.delete()`'s pk-clearing behavior and `Client.login()`'s fake-request internals.

## 5. Metrics Delta

| Metric | Before M8a | After M8a | Delta |
|---|---|---|---|
| Total tests | 332 | 426 | +94 |
| Full-suite runtime | ~180–185s | ~210s | +~25–30s |
| New M8a code coverage | N/A | 100% (services, views); 98–100% (models) | new |
| flake8 status | clean | clean (100-char width) | — |
| Codified rules | 18 | 18 | 0 new; 8 refined/extended |
| New templates | — | 5 | +5 |
| New URLs | — | 5 | +5 |
| New service functions | — | 4 | +4 |
| New models | — | 3 | +3 |
| New signal receivers | — | 1 | +1 |
| TODO(M8) stubs wired | — | 9 across 5 files | +9 |

## 6. FR/NFR Traceability Matrix

| FR/NFR | Requirement | Implementation | Test |
|---|---|---|---|
| FR-041 | System sends notifications | `notifications/services.py:31` `notify()` | `notifications/tests/test_services.py::NotifyServiceTests` |
| FR-042 | In-app read/unread indicator | `notifications/models.py:6,71`; `notifications/services.py:79` | `notifications/tests/test_models.py`, `test_navbar.py` |
| FR-073 | Logs key user actions | `core/services.py:37` `log_activity` + 6 wire-ins | `core/tests/test_services.py`, `accounts/tests/test_signals.py`, `applications/tests/test_signals.py` |
| FR-074 | Admin views a user's activity log | `dashboard/views.py:641` `UserActivityLogView` | `dashboard/tests/test_admin_permissions.py`, `test_admin_views.py` |
| FR-075 | Before/after state for admin actions | `core/services.py:65` `write_audit_log` + 8 wire-ins | `core/tests/test_services.py::WriteAuditLogServiceTests` |
| FR-076 | Admin views audit trail with filters | `dashboard/views.py:555` `AuditLogListView` | `dashboard/tests/test_admin_permissions.py`, `test_admin_views.py` |
| NFR-REL-03 | Transactions on multi-step writes | audit writes inside existing `@transaction.atomic` blocks | Phase 3a manual smoke test |
| NFR-SEC-05 | RBAC at view level | `AdminRequiredMixin` (2 URLs) + `LoginRequiredMixin` + query scoping (3 URLs) | 19 verified Rule 9 paths |
| NFR-PERF-02 | Pagination | `paginate_by=20/30`, 20-entry `DetailView` slice | — |
| NFR-PERF-03 | Indexed fields | composite/single indexes on all 3 new models | Query count contracts, checklist |

## 7. Deferred Work (with rationale)

- **Interview scheduling notifications → M8b/M9.** `applications/signals.py::on_interview_saved`'s `TODO(M8)` stub is pre-existing M5 code, deliberately outside Phase 5b's `application.submitted`-only scope.
- **`Skill.__str__` coverage gap → M9.** Pre-M8a code, 1 uncovered line, not exercised by the preserved `SkillModelTests`.
- **Notification preferences UI → later.** All users currently receive all notification types; opt-in/opt-out is out of M8a scope.
- **Async email delivery → M9.** M8a sends synchronously via `send_mail`; a task queue is an M9 concern.
- **HTML email templates → M9/M10.** Plain-text body only for now.
- **`accounts/services.py` refactor → M9.** At 400+ lines with 6 functions spanning 2 concerns (verification, moderation) — documented, not urgent.
- **Isolated smoke-test DB infrastructure → M9.** Ad-hoc shell smoke tests still rely on Rule 17's scoped-cleanup discipline against the dev database.

## 8. Demo Script for Viva

| # | Action | Expected Result | Demonstrates |
|---|---|---|---|
| 1 | Log in as a job seeker, look at the navbar | "Notifications" link visible, no badge if no unread items | FR-042 |
| 2 | Click "Notifications" | Notification inbox renders, empty state if nothing yet | FR-042, Rule 16 |
| 3 | (Seed a notification with a `related_url`) Click it | Redirects to the related page AND marks it read in one step | FR-042 UX, Rule 10 |
| 4 | Seed 2+ notifications, click "Mark all read" | Bulk update, all now read, badge disappears from navbar | FR-042, bulk `.update()` |
| 5 | Log out, log in as admin, approve a pending job | Job status flips to `PUBLISHED` | FR-054 (M7) + FR-075 |
| 6 | Log in as that job's employer | In-app notification present; email captured in the console/locmem backend | FR-041 |
| 7 | Log back in as admin, navigate to `/dashboard/admin/audit-log/` | The approval just performed appears in the audit trail | FR-076 |
| 8 | Filter the audit log by actor (self) | List narrows to only this admin's actions | FR-076 |
| 9 | Filter by action type (`approve`) | List narrows to only approvals | FR-076 |
| 10 | Navigate to `/dashboard/admin/users/<pk>/activity/` for any user | That user's login/registration/profile-update history renders | FR-074 |
| 11 | Point out a login entry's IP address column | Real IP shown for a real browser login (not `None`, unlike test-triggered logins) | FR-073, Rule 18 |
| 12 | Run `python manage.py test notifications.tests.test_models.NotificationModelTests.test_db_check_constraint_rejects_is_read_true_read_at_none` live | Passes — proves the read-state invariant is enforced at the database layer, not just in application code | Rule 10 canonical, 3-layer defense |

## 9. What's Next (M8b handoff)

- M8b builds directly on M8a's notification infrastructure — `notify()` and `count_unread()` are ready for any new feature that needs to alert a user.
- The `TODO(M8)` stub for interview-scheduling notifications remains in `applications/signals.py::on_interview_saved` — an M8b/M9 wire-in candidate using the exact same `notify()` call shape already established.
- SavedJob (FR-077, FR-078) — new model, list view, save/unsave action. Will likely follow the same `LoginRequiredMixin`-only, query-scoped pattern established for notifications (Rule 9 scope clarification applies directly).
- Chart.js analytics (FR-051, FR-060) — dashboard visualizations; any cross-app view (e.g., an analytics view in `dashboard/` reading `core`/`jobs` models) must apply the Rule 14 corollary from Phase 4b — check the *model's* app for a fallback-template collision, not just the view's own app.
- Reporting + CSV export (FR-058, FR-059) — admin-facing.
- All 18 rules continue to apply, no grace period. M8a's refinements are now the operative reading of Rules 6, 9, 14, and 15 going forward — not a one-off note specific to this milestone.
- Query count baseline established: `notifications_context` adds a fixed +1 query to every authenticated page render. M8b must not introduce further uncontrolled per-request context-processor overhead without documenting and bounding it the same way.
