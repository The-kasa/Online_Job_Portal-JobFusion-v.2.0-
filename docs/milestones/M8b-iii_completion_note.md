# M8b-iii — Reporting + CSV Export — Completion Note

**Milestone slice:** M8b-iii (Reporting + CSV Export — third and final of three M8b slices)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 4 (this document), single continuous session, 2026-07-07
**Framework:** Django 5.2 (LTS), Python `csv` stdlib module

> M8b-iii is the third and final slice of the M8b milestone. A comprehensive M8b completion summary is
> delivered as a companion document (`M8b_completion_summary.md`).

---

## 1. What Was Built

An admin can now generate three activity reports — user growth, job postings, and application volume —
over an arbitrary date range, view them as a table in the browser, and download the same data as a CSV
file with one click. Previously this data existed only implicitly, scattered across dashboard stat tiles
with no date-range control and no export path.

- 3 report services (`dashboard/services.py`): `get_user_growth_report`, `get_job_postings_report`,
  `get_application_volume_report` — each takes `date_from`/`date_to`, returns a dict of
  `labels`/`counts`/`total`/`csv_rows`
- 3 report views (`dashboard/views.py`): `UserGrowthReportView`, `JobPostingsReportView`,
  `ApplicationVolumeReportView` — each `LoginRequiredMixin` + `AdminRequiredMixin`, each supporting
  `?format=csv` on the same URL
- 3 URLs under `/dashboard/admin/reports/` plus a new "Reports" card on the admin dashboard
- 3 report templates + `_parse_date` extended with a `default` parameter (extracted seam from M8a's
  `AuditLogListView`, whose own call sites pass no default and remain provably unchanged)
- Tests: **39 new** (24 in the new `dashboard/tests/test_reports.py` + 15 Rule 9 permission tests added
  to the established `test_admin_permissions.py` home) — **518/518 passing**, 100% coverage on
  `dashboard/services.py` and `dashboard/views.py`

## 2. Rule Refinements Codified in M8b-iii

**Rule 15 state-vs-memory (second occurrence in M8b).** Phase 4 began with `test_reports.py` and the
15 permission tests already present on disk, matching spec, with no session record of writing them —
the same class of discrepancy as M8b-ii Phase 2. Verified against Phase 4's own STOP criteria (coverage,
query bounds, flake8, full regression) rather than assumed correct or silently rewritten; all criteria
passed. Two occurrences within one milestone establish this as a reliably-handled discipline, not a
one-off situation requiring fresh judgment each time.

**Rule 8 refinement — audit for all applicable seams, not just named references.** The task brief named
`audit_log.html` as the template reference; Phase 3's audit found `admin_dashboard.html`'s own
"Recent activity" summary-number card pattern (`display-6` numbers over `text-muted small` labels) was
an equally applicable, closer-to-home seam for the Reports card's internal styling. Refinement: a named
reference target doesn't exhaust the seams worth auditing for — a prompt's citation is a floor, not a
ceiling.

**Meta-discipline — structural rule inapplicability, named not ritualized.** Rule 14's cross-app
template-fallback corollary has no attachment point for plain `View` subclasses (`UserGrowthReportView`
et al.) — Django's implicit `ListView`/`DetailView` fallback mechanism simply doesn't exist for a bare
`View`. Phase 3 named this structural reason explicitly rather than performing a no-op verification pass
or silently skipping the question.

**Rule 15 reasoning-behind-convention (Phase 2).** This file's established convention favors
function-local imports to avoid cross-app circular imports — but that reason doesn't apply to stdlib
`csv` or `django.http.HttpResponse`, which have no circularity risk. Top-level imports were used instead
of blindly matching the sketch's function-local pattern. Matching a convention requires understanding
*why* it exists, not just mimicking its shape.

**Rule 8 additive extension (Phase 2).** `_parse_date` gained a `default` parameter for M8b-iii's
needs; M8a's own call sites in `AuditLogListView` pass no `default` argument and are provably unaffected.
Extending a shared helper additively, with the original behavior preserved by construction, is itself a
legitimate form of Rule 8 seam-honoring — not every extension needs a parallel new function.

**Helper-extraction discipline (Phase 1).** The `TruncDate` + `Count` + `order_by` pattern now appears
at 4 call sites (this milestone's 3 report services plus M8b-ii's employer timeline). Extraction was
considered and declined: the per-model date field and queryset differ at every call site, so a shared
helper's parameter surface wouldn't shrink meaningfully, and each site's own model context needs to stay
visible for a reader. Extraction decisions rest on architectural merit, not a raw call-count threshold.

## 3. Deferrals to the M8b Comprehensive Summary

- **M9 line-length codification (still pending).** Continues unresolved from M8b-i and M8b-ii.
- **Chart integration on reports.** M8b-iii ships tables only, per FR-058/FR-059's minimum viable scope;
  M8b-ii's `json_script` + Chart.js CDN pattern is available as an additive M9 change if requested.
- **Advanced report features.** PDF/Excel export, scheduled reports, report caching, custom columns, and
  saved report configurations are all out of M8b-iii's scope (FR-059 specifies CSV as the floor).
- **Fresh Reports card placement.** Placed as its own card between "Jobs by category" and the
  "Manage categories"/Django admin utility links — there was no pre-existing "quick links" section to
  slot into (`admin_dashboard.html` has no Audit Log/User Activity links either, a pre-existing gap, not
  one introduced here). ADR-worthy; ready for extension if M9/M10 add further report categories.
- **`csv.reader` test infrastructure — first use in the codebase.** M8b-iii is the first CSV-download
  endpoint; the test pattern (`csv.reader` over `response.content.decode().splitlines()`) is now an
  available seam for any future CSV endpoint.

## 4. What's Next: M9

- Security hardening pass, including the still-pending `accounts/services.py` refactor and isolated
  smoke-test DB infrastructure (both deferred since M7/M8a)
- Line-length codification — the ~100-char empirical convention has recurred, confirmed unrelated, in
  every milestone since M5 and is stable enough to formalize
- A decision on whether command-truncation discipline (M8b-ii Phase 3) becomes a numbered rule
- All 18 rules continue to apply, with M8b's cumulative refinements (Rules 6, 8, 15, plus the
  rule-application-surface and structural-inapplicability meta-disciplines) as the operative reading

**M8b-iii COMPLETE.**
