# M8b-ii — Chart.js Analytics — Completion Note

**Milestone slice:** M8b-ii (Chart.js Analytics — second of three M8b slices)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 4 (this document), single continuous session, 2026-07-07
**Framework:** Django 5.2 (LTS), Chart.js 4.4.0 (jsdelivr CDN)

> M8b-ii is the second of three slices of the broader M8b milestone. A comprehensive M8b completion
> summary — matching the M5/M6/M7/M8a format — will be delivered at M8b-iii's close.

---

## 1. What Was Built

Every dashboard (job seeker, employer, admin) now shows a live chart instead of a "Coming soon"
placeholder — a seeker sees their application status distribution, an employer sees their 30-day
applications timeline, and an admin sees jobs by category, all rendered client-side from real
aggregated data.

- Service layer (`dashboard/services.py`): 3 chart data dicts (`application_status_chart_data`,
  `applications_timeline_chart_data`, `jobs_by_category_chart_data`) added to the existing
  `get_job_seeker_stats`/`get_employer_stats`/`get_admin_stats` return payloads — zero new views or
  URLs, following the M8b-i-established "service returns dict, view passes to template" contract
- Template integration: 3 dashboard templates gained `<canvas>` + `json_script` + inline
  `extra_scripts` blocks — the codebase's **first use of `json_script`** and **first use of Chart.js**
- Rule 16 empty-state handling on all 3 charts (no applications / no recent activity / no categories
  all render a plain-language message, never a broken empty canvas)
- Tests: **479/479 passing** (464 baseline + 2 recalibration + 15 new). Coverage on
  `dashboard/services.py`: **100%**

## 2. Rule Refinements Codified in M8b-ii

**Rule 15 refinement (Phase 2, state-vs-memory verification).** Phase 2's audit found all 3 chart
templates already matching spec on disk, with no session record of writing them — session memory said
Phase 2 hadn't started; the codebase said it had. Refinement: session memory isn't a source of truth,
only the codebase is. When a phase's audit reveals matching-spec deliverables already exist, halt and
flag rather than silently rewriting or silently accepting credit — verify against the phase's own STOP
criteria first. Same principle as Rule 15's original scope (prompts aren't truth), one meta-level up.

**Meta-discipline about rule application surface (Phase 0).** The task prompt raised Rule 8
peer-code-seam and Rule 14 cross-app-template concerns for M8b-ii, but Phase 0's audit showed the
Option A architecture (inline `json_script`, zero new views) meant neither rule had anything to attach
to. Discipline: rules apply where they have surface; forcing one where the codebase creates no matching
failure mode is Rule 15 discipline in reverse — application as ritual, not risk mitigation. Not a new
rule, but a discipline about how the existing rules get applied.

**Rule 8 refinement (Phase 1, seam discipline at helper level).** The prompt sketched inline
`timezone.now() - timedelta(days=30)` and a fresh `Application` queryset; the codebase already had
`_days_ago(30)` and an already-filtered `applications` queryset ready to extend. Refinement: Rule 8's
peer-code-seam discipline extends below the view/model level to helpers, filters, and other reusable
constructs within the same file — any granularity where a seam exists is a reuse target.

**Rule 6 refinement (Phase 3, query positions from real traces).** Docstring breakdowns were written
from captured query traces, not source-order guesses — the seeker's 2 new counts fire at positions 5–6
(right after `hired`), not at the end as intuition would suggest. Refinement: `assertNumQueries`
breakdowns must reflect observed execution order; Django's lazy evaluation can diverge from source order.

**Rule 15 continued discipline** — six catches across the milestone:
- Phase 0: seeker chart needed 2 new counts (Rule 6 impact +2, not the sketch's assumed +1)
- Phase 0: employer's real bound was 14, not the recalled 13
- Phase 0: `jobs_by_category` was already `order_by`'d (M6 Rule 3 discipline paying off retroactively)
- Phase 0: `{% block extra_scripts %}` already existed in `base.html`, unmodified
- Phase 0: zero new views/URLs/templates needed — no Rule 8/14 application surface
- Phase 2: matching-spec deliverables already on disk (the state-vs-memory catch above)

**Command-truncation discipline (Phase 3).** An initial `flake8 dashboard/ | head -40` masked ~60
pre-existing violations in `test_services.py`, briefly making it look like ~60 lines needed fixing when
only ~10 were actually mine. Discipline: diagnostic commands with output limiters can hide the full
picture — verify against untruncated output before deciding what to fix. Same spirit as Rule 15, applied
to command hygiene rather than codebase claims.

## 3. Deferrals to the M8b-iii Comprehensive Summary

- **M9 line-length codification (still pending).** E501 hits persist in pre-M8b-ii code; the ~100-char
  empirical convention remains uncodified.
- **Chart interactivity deferred.** Drill-down, date-range selectors, export, real-time updates are
  M9/M10 UX polish, not M8b-ii scope.
- **Chart.js CDN vs. vendoring.** Currently jsdelivr CDN; vendoring for offline-first/CDN-independence
  is an additive M9/M10 concern if a security review calls for it.
- **Empty-state UX polish.** Plain-text empty messages today; richer illustrations/CTAs deferred.
- **Command-truncation discipline formalization.** Codified here as an operational discipline, not yet
  a numbered rule — whether it becomes Rule 19 or stays a discipline note is an M8b-iii-close decision.

## 4. What's Next: M8b-iii (Reporting + CSV Export)

Covers FR-058 (admin report generation over a date range) and FR-059 (CSV export). M8b-ii hands off:

- The dict-returning service contract established by `get_admin_stats` as the pattern CSV export
  endpoints should extend, not replace
- Rule 6's refinement (query positions from real traces) applying to any new report aggregates
- Rule 15's continued-discipline expectation: CSV endpoint design in any prompt still requires
  verification against real codebase conventions (existing view patterns, file-download headers, etc.)

All 18 rules continue to apply, with M8b-ii's Rule 6/Rule 8 refinements, the rule-application-surface
meta-discipline, and the command-truncation discipline now part of the operative reading.
