# M8b — Advanced UX Features — Completion Summary

**Milestone:** M8b (Advanced UX Features)
**Slices:** M8b-i (SavedJob), M8b-ii (Chart.js Analytics), M8b-iii (Reporting + CSV Export)
**Status:** ✅ Complete
**Duration:** Phase 0 (M8b-i audit) → Phase 5 (this document), spanning 2026-07-06 to 2026-07-07
**Framework:** Django 5.2 (LTS), Chart.js 4.4.0 (jsdelivr CDN), Python `csv` stdlib

---

## 1. What Was Built

M8b closes three independent gaps in the platform's day-to-day usability, one per slice, all building on
M8a's infrastructure without touching it. A job seeker can now save a job for later from the job list or
job detail page, unsave it the same way, and browse a dedicated "My saved jobs" list with a live count on
their dashboard — closing a gap where seekers had no way to bookmark jobs to compare before committing to
an application. Every dashboard — job seeker, employer, admin — now renders a real Chart.js visualization
instead of a "Coming soon" placeholder: a seeker sees a donut chart of their application status
distribution, an employer sees a line chart of their 30-day applications timeline, and an admin sees a bar
chart of jobs by category. And an admin can now generate three reports — user growth, job postings,
application volume — over an arbitrary date range, view them as an in-browser table, and download the
same data as CSV with one click.

Concrete deliverables, aggregated across all three slices:

- **1 new model:** `SavedJob` (`jobs/models.py`), with 1 new migration
- **10 service-layer touches:** 4 new functions (`save_job`, `unsave_job`, `get_saved_jobs`,
  `count_saved_jobs`) + 3 existing functions extended with chart-data dicts
  (`get_job_seeker_stats`/`get_employer_stats`/`get_admin_stats`) + 3 new functions
  (`get_user_growth_report`, `get_job_postings_report`, `get_application_volume_report`)
- **6 new views:** `SaveJobView`, `UnsaveJobView`, `SavedJobsListView` (M8b-i) +
  `UserGrowthReportView`, `JobPostingsReportView`, `ApplicationVolumeReportView` (M8b-iii) — M8b-ii
  added zero new views, extending the 3 existing dashboard views instead
- **6 new URLs**, same 3+3 split
- **9 distinct templates touched:** 4 new (`saved_jobs.html`, `report_user_growth.html`,
  `report_job_postings.html`, `report_applications.html`) + 5 modified (`job_list.html`,
  `job_detail.html`, `job_seeker_dashboard.html` — touched in both M8b-i and M8b-ii,
  `employer_dashboard.html`, `admin_dashboard.html` — touched in both M8b-ii and M8b-iii)
- **92 new tests** (38 in M8b-i, 15 in M8b-ii, 39 in M8b-iii), taking the suite from **426 to 518**
- **518/518 tests passing**, full-suite runtime ~315.6s
- **100% coverage** on every M8b-added service function and view; the one sub-100% figure
  (`jobs/views.py` at 96% after M8b-i) is entirely pre-existing M4 coverage debt, not new gaps

## 2. Architecture Decisions (ADRs)

### M8b-i: SavedJob

#### Decision: `SavedJob.job_seeker` is a FK to `JobSeekerProfile`, not `User`

- **Context:** a naive sketch would FK directly to `User`, since "the user who saved the job" is the
  most literal reading of the feature.
- **Options considered:** (1) FK to `User` directly; (2) FK to `JobSeekerProfile`, mirroring
  `Application`'s existing pattern.
- **Choice:** (2).
- **Rationale:** `docs/08_database_design.md` specifies `JobSeekerProfile`, and `Application` — the
  closest structural analogue in the codebase — already uses this exact pattern. A `User` FK would create
  an inconsistent second convention for "the job seeker side of a job-related record."
- **Consequence / trade-off:** none of note; `SavedJob` is a structural mirror of `Application` end to
  end (FK shape, `unique_together`, `related_name` conventions), which also makes it immediately legible
  to anyone who already understands `Application`.

### Decision: `SavedJob` lives in `jobs/models.py`, not `applications/`

- **Context:** a saved job touches both the `jobs` and `applications` domains conceptually — it's
  "the seeker's relationship to a job," which is also what `Application` represents.
- **Options considered:** (1) place it in `applications/`, next to `Application`; (2) place it in
  `jobs/`, per `docs/08`'s explicit placement.
- **Choice:** (2).
- **Rationale:** `docs/08` is this project's authoritative schema doc and places `SavedJob` under
  `jobs`. Rule 12 also argues for this independently: a save is semantically distinct from an
  application (verified by dedicated `SavedJobVsApplicationDistinctnessTests`) — housing it in
  `applications/` would blur that distinction architecturally even though the FK shapes look similar.
- **Consequence / trade-off:** `jobs/services.py` now owns both job-listing logic and saved-job logic;
  acceptable, as both are "things a job seeker does with/to a `Job`."

### Decision: `SaveJobView`/`UnsaveJobView` reuse `JobSeekerRequiredMixin`, not a manual check

- **Context:** the task prompt sketched a manual `HttpResponseForbidden` role check inline in each view.
- **Options considered:** (1) the sketch's manual check; (2) compose `LoginRequiredMixin` +
  `JobSeekerRequiredMixin`, exactly as `ApplyToJobView` already does for the identical authorization
  shape.
- **Choice:** (2).
- **Rationale:** Rule 8's peer-code-seam discipline — when a peer view already solves the identical
  authorization problem via an established mixin, reuse the mechanism rather than hand-rolling a parallel
  one. This also means `SaveJobView`/`UnsaveJobView` get the same 5-state Rule 9 matrix behavior
  (anonymous → redirect, wrong role → 403) for free, with no new code to get wrong.
- **Consequence / trade-off:** none; this is strictly less code than the sketch, with identical
  observable behavior to `ApplyToJobView`.

### Decision: `count_saved_jobs` lives in `jobs/services.py`, correcting the M6-era stub's implied home

- **Context:** the M6-era dashboard stub was named `core.services.count_saved_jobs` — written before
  `SavedJob`'s eventual model home was decided.
- **Options considered:** (1) honor the stub's literal module path (`core.services`); (2) place the
  real function in `jobs/services.py`, matching `docs/08`'s (later) architectural decision for the model
  itself.
- **Choice:** (2).
- **Rationale:** a stub's authoritativeness varies — one naming an *already-settled* location (like
  M8a's `notify()`, decided before the stub was written) is a contract; one naming a location that
  predates the real architectural decision is a placeholder, correctable once the real decision exists.
  `docs/08` settled `SavedJob`'s home after the M6 stub was written, so the stub's module path no longer
  reflects the actual architecture.
- **Consequence / trade-off:** the M6-era stub's exact import path is not preserved; `dashboard/services.py`
  now imports `count_saved_jobs` from `jobs.services` alongside the pre-existing `annotate_applicant_counts`.

### M8b-ii: Chart.js Analytics

### Decision: chart data delivered via inline `json_script`, not a separate JSON API endpoint

- **Context:** Chart.js needs its data as JSON in the browser; the two standard ways to get it there are
  a dedicated API endpoint fetched via `fetch()`, or embedding it directly in the page.
- **Options considered:** (1) a new JSON endpoint per chart (3 new views/URLs); (2) compute the chart
  data inside the existing `get_xxx_stats()` service functions already powering each dashboard, and embed
  it via Django's built-in `json_script` template filter.
- **Choice:** (2) — "Option A."
- **Rationale:** every dashboard already computes and passes a `stats` dict to its template every
  request; the chart data is just more keys in that same dict. A separate endpoint would mean a second
  round-trip, a second authorization check to get right, and 3 new URLs for data the page already has by
  the time it renders. `json_script` is a built-in, XSS-safe way to embed the same data as a `<script
  type="application/json">` block with zero new infrastructure.
- **Consequence / trade-off:** chart data can't be refreshed without a full page reload (no live-updating
  charts without further work) — acceptable, since none of the three charts have a stated real-time
  requirement (FR-051/FR-060 ask for visualization, not live updates).

### Decision: donut chart colors mirror `STATUS_COLOR`'s semantic mapping, hardcoded as hex

- **Context:** `applications/templatetags/applications_extras.py`'s `STATUS_COLOR` dict already maps
  each `Application.Status` value to a Bootstrap color name (used for status badges elsewhere in the
  app) — but Chart.js runs client-side JavaScript with no access to a server-side Python dict.
- **Options considered:** (1) pick arbitrary chart colors independent of the badge convention; (2)
  hardcode the donut segments' hex values to match each status's existing Bootstrap color assignment
  (`#6c757d` secondary/Submitted, `#0dcaf0` info/Under Review, `#0d6efd` primary/Shortlisted, `#dc3545`
  danger/Rejected, `#198754` success/Hired).
- **Choice:** (2).
- **Rationale:** a user who already associates "red" with "rejected" from status badges elsewhere in the
  app would find a donut chart using a different red-for-something-else confusing. Matching the existing
  visual language, even without a literal code-level import (impossible across the Python/JS boundary),
  keeps the platform's color semantics consistent.
- **Consequence / trade-off:** the mapping is duplicated (once in `STATUS_COLOR`, once as hardcoded hex
  in the template's inline `<script>`) rather than shared — a future status-color change would need to be
  applied in both places. Accepted for M8b-ii; a shared color-token approach is a plausible M9 cleanup if
  more charts are added.

### Decision: Chart.js loaded from the jsdelivr CDN, not vendored

- **Context:** M8b-ii is the codebase's first non-Bootstrap third-party JavaScript dependency.
- **Options considered:** (1) vendor `chart.js` as a static file served by Django; (2) load it from
  `cdn.jsdelivr.net`, matching how Bootstrap's own JS/CSS are already loaded in `base.html`.
- **Choice:** (2).
- **Rationale:** the codebase's only existing precedent for a third-party JS/CSS dependency (Bootstrap)
  already uses a CDN — matching that precedent avoids introducing a second delivery mechanism for the
  same class of dependency. CDN delivery also means no static-file pipeline changes for a class project
  under active development.
- **Consequence / trade-off:** dashboards depend on jsdelivr's availability; genuinely offline or
  CDN-restricted deployments would need vendoring. Flagged as an M9 consideration if a security/deployment
  review calls for it.

### Decision: exactly one chart per dashboard, not multiple

- **Context:** each dashboard's stats dict has more than one metric that could plausibly be charted
  (e.g., the admin dashboard also tracks recent 7-day signups/jobs/applications).
- **Options considered:** (1) chart every chartable metric per dashboard; (2) chart exactly the one
  metric FR-051/FR-060 call out per role (status distribution / applications timeline / jobs by
  category).
- **Choice:** (2).
- **Rationale:** FR-051 and FR-060 specify a scope of "trend visualizations" and "aggregated metrics"
  without demanding exhaustive coverage of every dashboard number; building one well-chosen chart per role
  satisfies the requirement without speculative extra scope.
- **Consequence / trade-off:** the "Recent activity (last 7 days)" admin card remains plain numbers, not
  a chart — an available, low-risk M9/M10 extension if requested.

### M8b-iii: Reporting + CSV Export

### Decision: three separate `View` subclasses, not one shared base class

- **Context:** `UserGrowthReportView`, `JobPostingsReportView`, and `ApplicationVolumeReportView` share
  an almost-identical shape (`_get_date_range()`, a `get()` that branches on `?format=csv`, a
  `_render_csv()`).
- **Options considered:** (1) a shared `BaseReportView` with per-subclass service/template/CSV-header
  overrides; (2) three independent classes with duplicated structure.
- **Choice:** (2).
- **Rationale:** every one of this file's 18 pre-existing view classes inherits directly from Django's
  own generic views/mixins — including `EmployerActionView`/`JobActionView`/`UserActionView`, a trio with
  *more* shared structure than these 3 reports (an identical `_ACTION_FORM_MAP`/`_get_target()`/
  `get_form_class()` shape) that was still written as 3 separate classes rather than factored into a
  shared base. Matching that established precedent won out over introducing this file's first custom
  base class for marginally less duplication.
- **Consequence / trade-off:** a future 4th report needs its own `_get_date_range()`/`_render_csv()`
  copy, not a subclass override — a deliberate, bounded amount of duplication in exchange for staying
  consistent with every other multi-class family in this file.

### Decision: CSV export via `?format=csv` on the same URL, not a separate download URL/view

- **Context:** the report needs both an HTML table view and a CSV download of the identical data.
- **Options considered:** (1) two URLs per report (`/reports/user-growth/` and
  `/reports/user-growth/csv/`); (2) one URL, branching on a `?format=csv` query parameter.
- **Choice:** (2).
- **Rationale:** both formats need the identical date-range-filtered data computed by the identical
  service call — a query-parameter format switch keeps that computation in one place per request, and
  matches a common REST-ish convention (format as a query parameter, not a URL segment) with no existing
  contradicting precedent in this codebase.
- **Consequence / trade-off:** the view's `get()` method has a small format-branch instead of two clean
  single-purpose methods; acceptable given how small each branch is (a single `if` before either a
  `render()` or a `_render_csv()` call).

### Decision: CSV built with Python's stdlib `csv` module, not a third-party library

- **Context:** rendering a downloadable CSV is a well-solved problem with multiple possible tools.
- **Options considered:** (1) a third-party package (e.g., `django-import-export`, `tablib`); (2)
  stdlib `csv.writer` directly against an `HttpResponse`.
- **Choice:** (2).
- **Rationale:** FR-059 only requires a correctly-formatted CSV download — stdlib `csv.writer` writing
  directly to an `HttpResponse` (itself file-like) satisfies this exactly, with zero new dependencies.
  No other CSV-generation need exists elsewhere in the codebase that would justify a heavier library.
- **Consequence / trade-off:** none identified; this is the minimum-dependency solution to the stated
  requirement.

### Decision: `_parse_date` extended with a `default` parameter, not replaced or duplicated

- **Context:** M8a's `AuditLogListView` already has a module-level `_parse_date(value)` helper that
  returns `None` on an invalid/missing date; M8b-iii's reports need a *default* date (last 30 days) when
  no `date_from`/`date_to` is supplied, not `None`.
- **Options considered:** (1) write a second, near-identical parsing function for M8b-iii's needs; (2)
  add an optional `default=None` parameter to the existing function, so the original no-argument call
  shape's behavior is unchanged.
- **Choice:** (2).
- **Rationale:** Rule 8 favors honoring and extending an existing seam over duplicating it — an additive,
  backward-compatible parameter extension is a legitimate way to do that, verified directly:
  `AuditLogListView`'s own call sites pass no `default` argument and are provably unaffected (covered by
  `ParseDateTests.test_no_default_argument_returns_none_on_invalid`).
- **Consequence / trade-off:** `_parse_date` now serves two slightly different semantic needs (M8a's
  "None means no filter applied" vs. M8b-iii's "None means fall back to a sensible default") through one
  function — documented via both call sites' own docstrings and this ADR, not left implicit.

### Decision: the Reports card is placed as its own dedicated card, a fresh layout decision

- **Context:** `admin_dashboard.html` has no pre-existing "quick links"/"utility links" section for the
  Reports card to slot into — it also has no Audit Log or User Activity links anywhere on the page (a
  pre-existing gap from M8a, not one introduced or corrected here).
- **Options considered:** (1) invent a plausible-looking placement and present it as if it matched an
  existing pattern; (2) place it as its own card in a sensible reading-order position (after the "Jobs by
  category" chart, before the page's two bottom-of-page utility links) and name this as a fresh decision.
- **Choice:** (2).
- **Rationale:** Rule 15's transparency discipline — when placement can't match an existing pattern,
  saying so explicitly preserves an accurate decision trail for whoever maintains this page next, rather
  than implying a consistency that doesn't exist.
- **Consequence / trade-off:** none material; documented here and in the M8b-iii slice note specifically
  so a future M9/M10 admin-dashboard reorganization has this context available.

### Decision: reports render as tables only — no Chart.js integration in M8b-iii

- **Context:** M8b-ii had just established a working `json_script` + Chart.js pattern one slice earlier.
- **Options considered:** (1) chart each report's data in addition to the table; (2) table only, per
  FR-058/FR-059's literal minimum viable scope.
- **Choice:** (2).
- **Rationale:** FR-058/FR-059 ask for report generation and CSV export — a table satisfies both
  directly. Adding charts on top would be scope expansion beyond what was asked, even though the pattern
  to do so now exists and is cheap to apply.
- **Consequence / trade-off:** none; explicitly deferred as a named, low-cost M9 addition rather than
  silently declined.

### Decision: `TruncDate` + `Count` + `order_by` stays inline at each of its 4 call sites

- **Context:** this exact aggregate pattern (`annotate(day=TruncDate(field)).values("day").annotate(
  count=Count("id")).order_by("day")`) now appears 4 times: M8b-ii's employer timeline and M8b-iii's 3
  report services.
- **Options considered:** (1) extract a shared helper parameterized by model/queryset/date-field; (2)
  leave each of the 4 call sites inline.
- **Choice:** (2).
- **Rationale:** each call site's queryset is pre-filtered differently (by company for the employer
  timeline, by date range for each report, occasionally by additional status filters) and each operates
  on a different model with a different date field name — a shared helper's parameter surface would not
  meaningfully shrink relative to the 4 lines it would replace, and having the specific model/field visible
  at each call site aids a reader more than a generic helper would. Extraction is warranted by
  architectural merit (a genuinely shrinking parameter surface, or a behavior that must stay in sync
  across call sites), not by a raw repetition count crossing some threshold.
- **Consequence / trade-off:** 4 near-identical aggregate blocks exist in the codebase today; acceptable,
  and revisited if a 5th call site's context suggests the calculus has changed.

## 3. Bugs Caught (and Why That Matters)

**Notable outcome: M8b's real-event count (≈16) is comparable to M7's (11) and M8a's (11), but its shape
differs.** M7 and M8a were dominated by implementation bugs and stale-assumption discoveries while adding
genuinely new infrastructure. M8b's events are predominantly *discovery-during-audit* and
*prompt-vs-codebase mismatches* — a natural consequence of building three features on top of already-mature
infrastructure (M5's `Application` pattern, M6's dashboard `stats` dict contract, M8a's notification/audit
plumbing) rather than adding new infrastructure from scratch.

1. **`SavedJob`'s FK sketched against `User`; `docs/08` specifies `JobSeekerProfile`** (M8b-i Phase 0)
   - *How discovered:* Phase 0's audit cross-checked the task prompt's model sketch against
     `docs/08_database_design.md` before writing any model code.
   - *Root cause:* the prompt's sketch took the most literal reading of "the user who saved the job"
     rather than the schema doc's actual, more specific design.
   - *Fix:* `SavedJob.job_seeker` FKs to `JobSeekerProfile`, matching `Application`'s precedent exactly.
   - *Lesson:* Rule 15 applies to prompt-supplied model sketches with the same weight as any other
     prompt claim — a schema doc, where one exists, wins.

2. **Manual `HttpResponseForbidden` sketched for `SaveJobView`/`UnsaveJobView`; `JobSeekerRequiredMixin`
   already exists** (M8b-i Phase 3)
   - *How discovered:* before implementing the prompt's sketch, checked `ApplyToJobView` (the closest
     peer view) for its own authorization approach.
   - *Root cause:* the prompt's sketch didn't reference existing authorization infrastructure at all.
   - *Fix:* composed `LoginRequiredMixin` + `JobSeekerRequiredMixin`, identical to `ApplyToJobView`.
   - *Lesson:* codified as a Rule 8 refinement — peer code sharing an authorization shape is a reuse
     target, not just prior-milestone-marked stubs.

3. **`test_saved_jobs_count_is_zero_stub`'s docstring was factually wrong, and had been all along**
   (M8b-i Phase 5)
   - *How discovered:* re-reading every touched test's docstring for accuracy before extending the file,
     not triggered by any failure — the test was passing.
   - *Root cause:* the docstring said "always 0 until notifications app ships" — wrong app name entirely,
     an M6-era copy-paste artifact. The test coincidentally still passed because a fresh fixture genuinely
     has zero saved jobs, masking that the test proved nothing about real (non-zero) behavior.
   - *Fix:* split into `test_saved_jobs_count_zero_when_no_saved_jobs` (honest docstring, same assertion)
     plus a new `test_saved_jobs_count_reflects_actual_saves` (actually exercises non-zero behavior).
   - *Lesson:* the same class of risk as M8a's `test_no_queries_triggered` rot, but *silent-pass* rather
     than *silent-crash* — a green test suite doesn't guarantee its docstrings, or even its real behavioral
     coverage, are accurate.

4. **Rule 5 factory collision on implicit-employer `make_job()` calls** (M8b-i Phase 5)
   - *How discovered:* `IntegrityError: UNIQUE constraint failed: accounts_user.username` when running
     new tests that called `make_job()` without an explicit `employer=` inside a method that already had
     another implicit-employer job.
   - *Root cause:* the same Rule 5 class established in M7 — factory defaults collide across multiple
     calls within one test method's transaction unless each call passes an explicit unique identifier.
   - *Fix:* introduced an explicit shared `self.employer`/`employer` variable per affected test method.
   - *Lesson:* Rule 5 discipline has to be re-applied fresh in every new test file — familiarity with the
     rule doesn't prevent the mistake from recurring.

5. **3 genuine coverage gaps found via Rule 13 gap analysis** (M8b-i Phase 5)
   - *How discovered:* a `coverage run --source=jobs` pass after the initial test round showed specific
     uncovered lines in `jobs/views.py`, distinct from a separately-identified batch of pre-existing,
     out-of-scope M4 gaps.
   - *Root cause:* `JobListView`'s new `saved_job_ids` context branch had no dedicated test.
   - *Fix:* added `JobListViewSavedJobIdsTests` (2 targeted tests) to close the genuine M8b-i-introduced
     gap, while explicitly leaving the pre-existing M4 gaps alone as out of scope.
   - *Lesson:* Rule 13's diagnose-before-fixing discipline applied to a coverage report specifically:
     classify each uncovered line as "mine" or "pre-existing" before deciding whether to act on it.

6. **Seeker's application-status chart needed 2 new counts, not the assumed 1** (M8b-ii Phase 0)
   - *How discovered:* re-deriving the donut chart's 5 required categories (Submitted, Under Review,
     Shortlisted, Rejected, Hired) against `get_job_seeker_stats`'s existing computed values during audit
     found only 3 already existed (`shortlisted`, `rejected`, `hired`); `submitted` and `under_review` were
     both missing.
   - *Root cause:* an earlier recollection of the function's state assumed it was "one count short," not
     two.
   - *Fix:* Phase 1 added both missing counts, correctly re-scoping the Rule 6 query-count impact to +2.
   - *Lesson:* audit against the actual current file, not a remembered approximation of it, before
     committing to an implementation-effort estimate.

7. **Employer's real dashboard query-count bound was 14, not the recalled 13** (M8b-ii Phase 0)
   - *How discovered:* cross-checked the task prompt's guessed bound of 13 against
     `EmployerStatsTests`' own docstring in the actual test file, rather than trusting the prompt's number.
   - *Root cause:* a stale recollection propagated into the prompt's own audit sketch.
   - *Fix:* corrected to 14 before Phase 1 began, avoiding a guaranteed later test-failure surprise.
   - *Lesson:* Rule 15 applies to numeric claims (query-count bounds) with the same rigor as claims about
     code structure — the test file's own docstring is the ground truth, not a prompt's restatement of it.

8. **`json_script`/Chart.js deliverables already existed on disk with no session record of authorship**
   (M8b-ii Phase 2)
   - *How discovered:* Phase 2's own audit-first step, reading the 3 dashboard templates before writing
     anything, found all 3 already matching the phase's own spec.
   - *Root cause:* work had been completed in a portion of the session not captured in the working
     summary carried forward at that point.
   - *Fix:* did not silently rewrite or silently take credit — verified the existing code against the
     phase's own STOP/verification criteria (coverage, query bounds, rendering) before accepting it as
     correct, then reported the provenance discrepancy transparently.
   - *Lesson:* codified as a Rule 15 refinement one level up from its original scope — session memory
     isn't a source of truth any more than a prompt is; only the actual codebase is. A phase's own
     verification criteria are what decide acceptance, not whether the work "feels" already done.

9. **Chart-count query positions came from real execution order, not source-code order** (M8b-ii Phase 3)
   - *How discovered:* ran `assertNumQueries` with a deliberately-wrong bound to force Django's full
     captured-query trace into the test output, then read the real breakdown.
   - *Root cause:* an initial docstring draft assumed the seeker's 2 new counts would execute at the end
     of the query sequence (matching where they appear in the source); the real trace showed they fire at
     positions 5–6, immediately after the pre-existing `hired` count.
   - *Fix:* wrote the final docstring breakdown from the observed trace, not source-order intuition.
   - *Lesson:* codified as a Rule 6 refinement — Django's lazy evaluation order can diverge from a
     function's source-code order; `assertNumQueries` breakdowns must reflect observed execution, always.

10. **`flake8 dashboard/ | head -40` masked ~60 pre-existing violations** (M8b-ii Phase 3)
    - *How discovered:* a follow-up run without the `| head -40` truncation showed a much larger set of
      E501 hits than the initial truncated view suggested.
    - *Root cause:* a diagnostic command's own output limiter hid the full picture, briefly making it
      look like ~60 lines needed fixing when only ~10 were actually introduced by this milestone.
    - *Fix:* re-ran untruncated, correctly attributing the ~60 to pre-existing debt and the ~10 to this
      milestone's own new lines.
    - *Lesson:* command hygiene is a Rule 15 concern too — a truncated diagnostic output is itself a claim
      that needs verifying before acting on it, the same discipline applied to codebase claims generally.

11. **Reports card architectural convention conflict: shared base class vs. 3 separate classes**
    (M8b-iii Phase 2)
    - *How discovered:* before implementing the 3 report views, noticed their near-identical shape and
      considered a shared `BaseReportView` — then checked this file's own precedent for multi-class
      families with shared structure.
    - *Root cause:* `EmployerActionView`/`JobActionView`/`UserActionView` already establish, with *more*
      shared structure than the 3 reports have, that this file's convention is separate classes, not a
      shared base.
    - *Fix:* wrote 3 separate `View` subclasses, matching the established precedent (see ADR above).
    - *Lesson:* a locally-appealing abstraction should be checked against the file's actual existing
      precedent before being introduced as that file's first exception to its own pattern.

12. **Import-style deviation caught before it was written: function-local vs. top-level** (M8b-iii
    Phase 2)
    - *How discovered:* before adding `import csv` and the `HttpResponse` import, checked *why*
      `dashboard/views.py`'s existing convention favors function-local imports (cross-app circular-import
      avoidance) rather than just copying the pattern's shape.
    - *Root cause:* the task prompt's own sketch used function-local imports for `csv`/`HttpResponse`,
      mimicking the file's visual convention without the reasoning behind it applying.
    - *Fix:* used top-level imports for both, since neither `csv` (stdlib) nor `django.http` (no
      cross-app dependency on this file) carries any circular-import risk.
    - *Lesson:* codified as a Rule 15 refinement — matching a convention requires understanding the reason
      it exists, not just reproducing its surface shape in a context where the reason doesn't apply.

13. **Rule 14's cross-app corollary is structurally inapplicable to the 3 report views** (M8b-iii
    Phase 3)
    - *How discovered:* considered whether Rule 14's "check the model's app for a template-fallback
      collision" corollary (from M8a) applied to `UserGrowthReportView` et al.
    - *Root cause:* none — this is a structural non-issue, not a bug. Plain `View` subclasses have no
      implicit-template-fallback mechanism at all (that mechanism belongs to `ListView`/`DetailView`'s
      `MultipleObjectTemplateResponseMixin`), so there is nothing for the corollary to attach to.
    - *Fix:* none needed; named the structural reason explicitly rather than performing a no-op
      verification pass or silently skipping the question.
    - *Lesson:* codified as a meta-discipline — when a rule doesn't apply for a structural reason, saying
      so is itself the correct discipline; neither ritual verification nor silent omission is.

14. **Reports card had no existing placement pattern to match** (M8b-iii Phase 3)
    - *How discovered:* looked for a "quick links"/utility-links section on `admin_dashboard.html` to
      slot the Reports card into, and found none — nor any pre-existing Audit Log/User Activity links on
      that page at all.
    - *Root cause:* not a bug in the traditional sense — a genuine absence of precedent to follow.
    - *Fix:* placed the card in a sensible reading-order position and named the decision as fresh in an
      inline template comment and this document's ADR, rather than implying it matched a pattern that
      doesn't exist.
    - *Lesson:* Rule 15's transparency principle extends to layout/placement decisions, not just
      code/behavior claims — pretending consistency where none exists misleads future maintainers more
      than admitting a fresh call.

15. **`test_reports.py` and 15 Rule 9 permission tests already existed on disk when Phase 4 began**
    (M8b-iii Phase 4)
    - *How discovered:* Phase 4's audit-first step, reading `dashboard/tests/` before writing anything,
      found both the new test file and the permission-test additions already present, matching the
      phase's own sketch closely.
    - *Root cause:* same class of situation as event #8 (M8b-ii Phase 2) — work existed from outside the
      portion of session context carried forward.
    - *Fix:* verified fully against Phase 4's own STOP criteria (518/518 regression, Rule 9 15/15, Rule 6
      bounds with real breakdowns, 100% coverage on services/views, flake8-clean) before accepting;
      reported the provenance transparently rather than silently claiming fresh authorship.
    - *Lesson:* two occurrences of the same state-vs-memory situation within one milestone (M8b-ii Phase
      2 and M8b-iii Phase 4) establish it as a recurring, reliably-handled discipline — not a one-off
      exception requiring fresh judgment each time it comes up.

16. **The task brief's own tally of "93 new tests" doesn't match the actual delta** (Phase 5, this
    document)
    - *How discovered:* recomputing each slice's test delta independently from the actual completion
      notes and this session's own suite runs, rather than accepting the Phase 5 brief's arithmetic at
      face value: M8b-i's own completion note states 464/464 (426 baseline + 38 new: "34 new + 4 Rule
      13 gap-closing"), M8b-ii's states 479/479 (464 + 15 new), and this session directly measured
      M8b-iii's 518/518 (479 + 39 new). 38 + 15 + 39 = 92, and 426 + 92 = 518 — both check out exactly.
      The brief's own "39 + 15 + 39 = 93" mis-stated M8b-i's delta as 39 rather than 38.
    - *Root cause:* an arithmetic slip in the summary brief itself, not a codebase or test-suite issue.
    - *Fix:* this document reports 92 as the verified delta throughout, not 93.
    - *Lesson:* Rule 15 discipline applies to a phase brief's own summary arithmetic, too — a document
      instructing this very completion summary is itself a claim to verify, not a number to transcribe.

## 4. Codified Project Rules (cumulative, all 18, M8b refinements marked)

- **Rule 1:** `{% comment %}...{% endcomment %}` only — never `{# ... #}` for a multi-line comment in
  any Django template.
- **Rule 2:** reverse accessors in templates are forbidden; anything needing "the current X" must be
  pre-scoped in the view/service.
- **Rule 3:** any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit `.order_by(...)`
  (applied fresh in all 4 M8b `TruncDate`+`Count` aggregates).
- **Rule 4:** verify by consequence — when an operation's success depends on a specific fact, verify
  that fact empirically rather than trust a plausible-sounding claim.
- **Rule 5:** factory defaults must avoid silent UNIQUE collisions — explicit unique-field arguments
  across every call in one test/script (recurred and was caught again in M8b-i Phase 5).
- **Rule 6 (refined again in M8b-ii):** `assertNumQueries` breakdowns must reflect *observed execution
  order* from a real captured trace, not source-code order — Django's lazy evaluation can diverge from
  where a computation appears in the source (event #9 above).
- **Rule 7:** every branch in every `test_func()` must be exercised by a test.
- **Rule 8 (refined four times across M8b):** (a) M8b-i Phase 0 — a stub's authoritativeness depends on
  whether it names an already-settled location or a not-yet-decided one; (b) M8b-i Phase 3 — peer code
  sharing an authorization shape is a Rule 8 reuse target, not just prior-milestone-marked stubs; (c)
  M8b-ii Phase 1 — the peer-code-seam discipline extends below the view/model level to helpers and
  already-filtered querysets within the same file; (d) M8b-iii Phase 2/3 — additive, backward-compatible
  extension of a shared helper (`_parse_date`'s `default` parameter) is a legitimate form of seam-honoring,
  and a named reference target in a prompt doesn't exhaust the seams worth auditing for.
- **Rule 9:** the 5-state role matrix applies to role-mixin-gated URLs (all 6 new M8b-i/M8b-iii views
  use it, 30 verified paths combined); `LoginRequiredMixin`-only URLs get the M8a-established alternate
  model. No new scope changes in M8b — reused as established.
- **Rule 10:** paired-flag invariants verified via observable behavior at multiple layers — no new
  paired flags introduced in M8b; existing discipline carried forward with no drift.
- **Rule 11:** verify a file's existing content before any full-file edit, even when adding something
  new — applied at every phase's audit step across all three M8b slices.
- **Rule 12:** avoid semantic overloading — `SavedJob` kept structurally and behaviorally distinct from
  `Application` (M8b-i), and the 3 M8b-iii reports were tested as 3 separate concerns/classes rather than
  one parameterized "which report" test class, specifically to keep failure attribution clear.
- **Rule 13:** diagnose before fixing — a coverage gap is signal demanding investigation, not noise;
  applied to `jobs/views.py`'s coverage report in M8b-i Phase 5 (3 genuine gaps closed, pre-existing gaps
  correctly left alone).
- **Rule 14 (structural-inapplicability corollary added in M8b-iii):** the M8a cross-app
  template-fallback corollary presumes a `ListView`/`DetailView`-style implicit fallback mechanism exists
  to check — for a plain `View` subclass (no such mechanism at all), the corollary has no attachment
  point. Name the structural reason rather than performing a ritual check or silently skipping it.
- **Rule 15 (refined five times across M8b — the milestone's most active rule):** (a) M8b-i — prompts
  remain a verification target across every phase, not just at kickoff (5 distinct catches in one
  slice); (b) M8b-i Phase 5 — a stub-era test can pass while its docstring is factually wrong,
  masking that it proves nothing about real (non-stub) behavior — "silent-pass rot," a sibling of M8a's
  "silent-crash rot"; (c) M8b-i Phase 5 — convention consistency is judged *per file*, not just per app;
  (d) M8b-ii Phase 2, reinforced M8b-iii Phase 4 — session memory is not a source of truth any more than a
  prompt is; a phase's own STOP/verification criteria decide acceptance of pre-existing deliverables,
  found twice in M8b and now a reliably-handled discipline; (e) M8b-iii Phase 2 — matching a codebase
  convention requires understanding *why* it exists, not just copying its surface shape into a context
  where the reason doesn't apply.
- **Rule 16:** empty AND populated states both tested — applied to `SavedJobsListView` (M8b-i), all 3
  chart empty-states (M8b-ii), and all 3 reports' inverted-date-range rendering plus header-only CSV
  (M8b-iii).
- **Rule 17:** ad-hoc smoke-test cleanup scoped to exactly what a script itself created — no new
  smoke-test cleanup scripts introduced in M8b; existing discipline carried forward.
- **Rule 18:** Django internal API behavior verified against actual installed-version source, not
  assumed — no new internal-API claims arose in M8b requiring fresh verification beyond M8a's.
- **Meta-discipline (new in M8b-ii, applied again in M8b-iii):** rules apply where they have surface —
  forcing a rule's ritual verification onto a phase where the codebase creates no matching failure mode
  is Rule 15 discipline in reverse (application as ritual, not risk mitigation). Not a new numbered rule,
  but a discipline about *how* the existing 18 rules get applied.
- **Meta-discipline (new in M8b-iii):** transparent architectural decisions — when a placement or design
  choice can't match an existing pattern, name the decision as fresh rather than implying a consistency
  that doesn't exist. Preserves an accurate ADR trail for future maintainers.
- **Command-truncation discipline (M8b-ii, still operational, not yet numbered):** a diagnostic command's
  own output limiter (`| head -N`, etc.) can hide the true scope of a finding — verify against untruncated
  output before deciding what a result means. Whether this becomes Rule 19 is an M9 decision.

## 5. Metrics Delta

| Metric | Before M8b | After M8b | Delta |
|---|---|---|---|
| Total tests | 426 | 518 | +92 |
| Full-suite runtime | ~210s | ~315.6s | +~105s |
| New M8b code coverage | N/A | 100% (all new services/views); `jobs/views.py` at 96% (pre-existing M4 gaps only) | new |
| flake8 status | clean | clean (all new files; pre-existing E501 debt unrelated, confirmed each slice) | — |
| Codified rules | 18 | 18 | 0 new numbered rules; Rules 6/8/14/15 refined, 2 new meta-disciplines, 1 operational discipline |
| New templates (new + modified, distinct files) | — | 9 (4 new, 5 modified) | +9 |
| New URLs | — | 6 | +6 |
| New views | — | 6 | +6 |
| New service functions (new + extended) | — | 10 (7 new, 3 extended) | +10 |
| New models | — | 1 (`SavedJob`) | +1 |
| New migrations | — | 1 | +1 |

## 6. FR/NFR Traceability Matrix

| FR/NFR | Requirement | Implementation | Test |
|---|---|---|---|
| FR-077 | Job seeker saves a job for later | `jobs/services.py::save_job`/`unsave_job` | `jobs/tests/test_saved_jobs.py::SaveJobViewTests`, `UnsaveJobViewTests` |
| FR-078 | Job seeker views a list of saved jobs | `jobs/views.py::SavedJobsListView` | `jobs/tests/test_saved_jobs.py::SavedJobsListViewTests` |
| FR-051 | Chart.js trend visualizations per dashboard | 3 dashboard templates' `<canvas>` + inline `<script>` blocks | Manual smoke test (Phase 2), `dashboard/tests/test_services.py` (data structure) |
| FR-060 | Aggregated metrics feeding visualizations | `dashboard/services.py::get_job_seeker_stats`/`get_employer_stats`/`get_admin_stats` chart-data keys | `dashboard/tests/test_services.py` |
| FR-058 | Admin generates reports over a date range | `dashboard/views.py::UserGrowthReportView`/`JobPostingsReportView`/`ApplicationVolumeReportView` | `dashboard/tests/test_reports.py::ReportServiceDataStructureTests`, `ReportEmptyRangeTests` |
| FR-059 | CSV export of report data | `_render_csv()` on each report view, `?format=csv` | `dashboard/tests/test_reports.py::UserGrowthReportCSVTests`, `JobPostingsReportCSVTests`, `ApplicationVolumeReportCSVTests` |
| NFR-SEC-05 | RBAC at view level | `JobSeekerRequiredMixin` (3 URLs), `AdminRequiredMixin` (3 URLs) | 30 verified Rule 9 paths across M8b-i + M8b-iii |
| NFR-PERF-02 | Pagination | `SavedJobsListView` (`paginate_by`, matching `job_list.html`'s existing pattern) | `SavedJobsListViewTests::test_query_count_bounded` |
| NFR-PERF-03 | Bounded, stable query counts | `assertNumQueries` on all new views | `dashboard/tests/test_reports.py::ReportViewQueryBoundTests`, `dashboard/tests/test_services.py` |

## 7. Deferred Work (with rationale)

- **M9 line-length codification → M9.** The ~100-char empirical convention has recurred, confirmed
  unrelated, in every milestone since M5 (M5, M6, M7, M8a, and now all three M8b slices) — stable enough
  to formalize as a documented exception instead of hand-verifying every phase.
- **Command-truncation discipline formalization → M9.** Codified as an operational discipline in
  M8b-ii; whether it becomes a numbered Rule 19 is an M9-close decision.
- **Chart interactivity (drill-down, date-range selectors, real-time updates) → M9/M10.** Explicitly
  out of M8b-ii's FR-051/FR-060 scope.
- **Chart.js CDN vs. vendoring → M9/M10.** Currently jsdelivr CDN; vendoring is an additive concern if a
  security/deployment review calls for offline-first or CDN-independence.
- **Chart integration on reports → M9.** M8b-iii ships tables only; M8b-ii's `json_script`/Chart.js
  pattern is available as a low-cost additive change.
- **Advanced report features (PDF/Excel export, scheduled reports, caching, custom columns, saved
  configs) → later milestones.** All out of FR-058/FR-059's stated minimum (CSV export).
- **Navbar "Saved Jobs" link → M9/M10 UX polish.** No "My Applications" navbar precedent exists to
  mirror; the dashboard stat tile already covers discoverability without inventing a one-off pattern.
- **`accounts/services.py` refactor → M9 (carried over from M7/M8a).** Still pending, still documented,
  still not urgent.
- **Isolated smoke-test DB infrastructure → M9 (carried over from M7/M8a).** Ad-hoc shell smoke tests
  still rely on Rule 17's scoped-cleanup discipline against the dev database.
- **Pre-existing coverage debt (`jobs/views.py`, `Skill.__str__`, `dashboard/forms.py` lines 50/169) →
  M9.** A running list across M8a and M8b of small, pre-existing, out-of-scope gaps M9 could close in one
  pass.
- **Shared color-token approach for chart/badge color consistency → M9, if more charts are added.** The
  donut chart's hardcoded hex values duplicate `STATUS_COLOR`'s mapping rather than sharing a single
  source of truth; low priority at the current scale (one chart using status colors).

## 8. Demo Script for Viva

| # | Action | Expected Result | Demonstrates |
|---|---|---|---|
| 1 | Log in as a job seeker, browse the job list | Each job card shows a "Save" button | FR-077 |
| 2 | Click "Save" on a job | Button flips to "Unsave" in place, no page reload required beyond form submit | FR-077 |
| 3 | Go to the job seeker dashboard | "Saved jobs" stat tile shows a real count, clickable through to the list | FR-078 |
| 4 | Click the "Saved jobs" tile | Dedicated saved-jobs list renders, paginated | FR-078, NFR-PERF-02 |
| 5 | On the same dashboard, scroll to "Application status distribution" | A real donut chart renders (or a plain-language empty state if no applications yet) | FR-051, FR-060, Rule 16 |
| 6 | Log out, log in as an employer, view the employer dashboard | A line chart shows applications received over the last 30 days | FR-051, FR-060 |
| 7 | Log out, log in as an admin, view the admin dashboard | A bar chart shows jobs by category | FR-051, FR-060 |
| 8 | On the admin dashboard, find the "Reports" card | Three buttons: User growth, Job postings, Applications | FR-058 |
| 9 | Click "User growth" | A table renders with a default last-30-days date range | FR-058 |
| 10 | Adjust `date_from`/`date_to` in the URL and reload | Table content updates to the new range; an inverted range renders a clean empty-state message, not an error | FR-058, Rule 16 |
| 11 | Append `?format=csv` to the same URL | Browser downloads a `.csv` file named with the date range | FR-059 |
| 12 | Open the downloaded CSV | Header row (`Date, Registrations`) plus one row per day with data present | FR-059 |
| 13 | Log in as a job seeker or employer and attempt to visit `/dashboard/admin/reports/user-growth/` directly | 403 Forbidden — reports are admin-only | NFR-SEC-05, FR-058 |

## 9. What's Next (M9 handoff)

- M9 is a security-hardening and refactoring milestone, not a new-feature milestone — no new FR/NFR
  scope is expected to open in it based on M8b's own deferrals.
- The `accounts/services.py` refactor and isolated smoke-test DB infrastructure are now two milestones
  overdue (deferred since M7, reaffirmed in M8a, reaffirmed again here) — genuine M9 candidates rather
  than further deferrals.
- Line-length codification has recurred as a confirmed-unrelated finding in every single milestone since
  M5 — M9 is the natural point to formalize it once, rather than re-verify it by hand a sixth time.
  The command-truncation discipline (M8b-ii) is a similarly good candidate for the same treatment: decide
  whether it earns a numbered rule (Rule 19) or stays an operational note.
- Chart.js's CDN-only delivery and the donut chart's duplicated color mapping are both flagged,
  low-urgency items an M9 security/consistency pass could pick up alongside its other work.
- All 18 rules, plus M8b's refinements to Rules 6, 8, 14, and 15, plus the two new meta-disciplines
  (rule-application-surface, transparent-architectural-decisions) and the command-truncation discipline,
  are now the operative reading for M9 and every milestone after it — no grace period.

**M8b COMPLETE. Ready for M9 GO.**
