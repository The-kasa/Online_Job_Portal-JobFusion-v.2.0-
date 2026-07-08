# M8b-i — SavedJob Feature — Completion Note

**Milestone slice:** M8b-i (SavedJob: Save/Unsave + Saved Jobs List — one of three M8b slices)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 6 (this document), single continuous session, 2026-07-06
**Framework:** Django 5.2 (LTS), PostgreSQL-ready (SQLite dev)

> M8b-i is one of three slices of the broader M8b milestone. A comprehensive M8b completion summary —
> matching the M5/M6/M7/M8a format — will be delivered at M8b-iii's close.

---

## 1. What Was Built

A job seeker can now save a job for later from the job list or job detail page, unsave it the same way,
and browse a dedicated "My saved jobs" list — closing a gap where seekers had no way to bookmark jobs to
compare before applying.

- `SavedJob` model (`jobs/models.py`): FK to `Job` and `JobSeekerProfile`, both `CASCADE`,
  `unique_together` preventing duplicate saves, newest-first ordering
- Services: `save_job`, `unsave_job` (both idempotent), `get_saved_jobs`, `count_saved_jobs`
- Views: `SaveJobView`, `UnsaveJobView` (POST-only), `SavedJobsListView` (paginated) — all gated via
  `LoginRequiredMixin` + `JobSeekerRequiredMixin`
- URLs: `saved/`, `<slug>/save/`, `<slug>/unsave/`, correctly ordered ahead of `<slug:slug>/`
- Templates: `job_list.html`/`job_detail.html` restructured for Save/Unsave buttons; new `saved_jobs.html`
- Dashboard: the M6-era `saved_jobs_count` stub wired to real data, plus a new clickable stat tile
- Tests: **464/464 passing** (426 baseline + 34 new + 4 Rule 13 gap-closing). Coverage on the new
  `SavedJob` model/services: 99–100% (the one uncovered line in each is pre-existing, out of scope);
  `jobs/views.py`: 96% after closing 3 genuine M8b-i gaps
- 1 of the 9 M8-scope TODO stubs tracked since M7 is now wired to real code

## 2. Rule Refinements Codified in M8b-i

**Rule 8 refinement (Phase 3) — peer-code seams are Rule 8 targets too.** The task prompt sketched a
manual `HttpResponseForbidden` check for `SaveJobView`/`UnsaveJobView`, but `ApplyToJobView` already
composes `LoginRequiredMixin` + `JobSeekerRequiredMixin` for the identical authorization shape. Reused
that mixin instead of hand-rolling a parallel check. Refinement: Rule 8 extends beyond prior-milestone
stubs to any peer code sharing an authorization shape — reuse the mechanism, don't reinvent it.

**Rule 8 refinement (Phase 0) — TODO stubs vary in authoritativeness.** The M6-era dashboard stub named
`core.services.count_saved_jobs`, written before `SavedJob`'s home was decided; `docs/08` places it under
`jobs/`. Refinement: a stub naming an already-decided-location function (M8a's `notify()` precedent) is a
contract; a stub naming a never-settled module is a placeholder, correctable against real architecture.

**Rule 15 continued discipline** — five distinct catches this milestone:
- Phase 0: `SavedJob`'s FK sketched against `User`; `docs/08` specifies `JobSeekerProfile`
- Phase 2: function-local service imports sketched; `jobs/services.py` imports at module top
- Phase 3: manual `HttpResponseForbidden` sketched; the codebase already has `JobSeekerRequiredMixin`
- Phase 4b: prompt claimed "make the existing tile clickable" — no such tile existed
- Phase 4b: prompt claimed a "My Applications" navbar precedent — no such link exists anywhere

Prompts remain a Rule 15 target across every phase, not just at kickoff.

**Rule 15 refinement continuation (Phase 5) — silent-pass test rot.**
`test_saved_jobs_count_is_zero_stub`'s docstring said "always 0 until notifications app ships" — wrong
app, an M6 copy-paste artifact. The test kept *passing* throughout (a fresh fixture genuinely has zero
saved jobs), masking that it proved nothing about real behavior. Same class as M8a's
`test_no_queries_triggered`, but silent-pass rather than silent-crash. Split into
`test_saved_jobs_count_zero_when_no_saved_jobs` (honest docstring) plus a new companion
`test_saved_jobs_count_reflects_actual_saves` — distinct behaviors, distinct tests.

**Convention consistency at the file level (Phase 5).** `test_public_views.py` has its own local
`make_job()`/`User.objects.create_user()` factory, distinct from the shared `applications.tests.
factories`. New tests matched that file's own convention. Refinement: consistency is judged per file,
not just per app; cross-file harmonization is deliberate M9 work, not a feature-phase side effect.

## 3. Deferrals to the M8b-iii Comprehensive Summary

- **M9 line-length codification (pending).** Pre-existing >100-char lines recur every milestone since
  M5, confirmed unrelated each time. Stable enough now to formalize as a documented exception rather
  than re-verify by hand every phase.
- **Navbar "Saved Jobs" link deferred.** No "My Applications" precedent exists to mirror; adding one
  unilaterally would invent a new pattern. The dashboard tile already covers discoverability. Deferred
  to M9/M10 UX work addressing both links symmetrically.
- **`_stat_tile.html`'s `href` — first real use, not a deferral.** The partial supported click-through
  since M6, undocumented in practice until this milestone's saved-jobs tile — a quiet Rule 8 payoff.
- **Pre-existing coverage debt (M4 code).** 8 uncovered lines in `jobs/views.py` plus one each in
  `models.py`/`services.py`, all pre-existing. Alongside M8a's `Skill.__str__` gap, forms a "pre-M8a
  quality debt" list M9 can close in one pass.
- **`test_public_views.py` factory harmonization** — preserved per the file-level consistency
  refinement above; an M9 test-suite harmonization candidate.

## 4. What's Next: M8b-ii (Chart.js Analytics)

Covers FR-051 (Chart.js trend visualizations) and FR-060 (aggregated metrics feeding them), replacing
the "Coming soon" placeholder in `job_seeker_dashboard.html`. M8b-i hands off:

- The `count_saved_jobs`/`get_job_seeker_stats` contract (service returns a dict, view passes it to the
  template) as the pattern any Chart.js data endpoint should follow
- Rule 8's peer-code-seam refinement: new analytics views likely share authorization shape with the
  existing dashboard view family — reuse those mixins
- Rule 14's cross-app corollary, if an analytics view lives in `dashboard/` but reads `jobs`/
  `applications` models — verify template fallback against the model's app, not the view's

Any new context processor or `annotate()` needs a documented Rule 6 breakdown. All 18 rules continue to
apply, with M8b-i's two Rule 8 refinements and Rule 15's file-level clause now part of the operative
reading.
