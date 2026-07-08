# Project Rules Catalog

This is the canonical, milestone-independent home for this project's cumulative discipline —
19 numbered rules plus meta-disciplines that describe *how* the rules themselves get applied. It
exists so that each milestone's completion summary can reference this catalog instead of
re-transcribing the full, ever-growing list — reducing duplication of claims across documents, in
the same spirit as Rule 15.

**How to read this file:** each rule's origin milestone is noted, along with every milestone that
refined or extended it. This file is updated at the close of any milestone that adds or refines a
rule; milestone completion summaries should link here rather than restate the catalog in full.

**Established:** M9 Phase 1, consolidating the catalog carried forward (and restated in full) by
M5, M6, M7, M8a, and M8b's own completion summaries.

---

## The 19 Rules

- **Rule 1** (M5): `{% comment %}...{% endcomment %}` only — never `{# ... #}` for a multi-line
  comment in any Django template.

- **Rule 2** (M5): reverse accessors in templates are forbidden; anything needing "the current X"
  must be pre-scoped in the view/service.

- **Rule 3** (M5): any `.annotate(Count/Sum/Avg(...))` must be followed by an explicit
  `.order_by(...)`.

- **Rule 4** (M5; refined M9): verify by consequence — when an operation's success depends on a
  specific fact, verify that fact empirically rather than trust a plausible-sounding claim.
  **M9 refinement (Phase 5b-iii, test-writing discipline):** when a test assertion fails against
  actual behavior, investigate whether the behavior or the assertion is correct — do not adjust the
  assertion to match the observation. Adjusting to make a test pass produces a passing test that
  proves nothing about the intended guarantee. (A first-draft django-axes test expected a
  cross-username lockout NOT to trigger; investigating instead of loosening the assertion revealed
  the lockout was the correct, intended behavior — the test's own premise was wrong, not the
  security config.)

- **Rule 5** (M5/M7): factory defaults must avoid silent UNIQUE collisions — explicit unique-field
  arguments across every call in one test/script. Recurs in nearly every milestone as new test
  files are written; familiarity with the rule does not prevent the mistake from recurring.

- **Rule 6** (M5; refined M8a, refined again M8b-ii): `assertNumQueries` bounds assert stability
  under scale within a specific measured scope. **M8a refinement:** queries fired during test setup
  (login, fixture creation, a signal fired by fixture creation) don't count against a later,
  separately-wrapped assertion; does not apply to single-object mutation services. **M8b-ii
  refinement:** breakdowns must reflect *observed execution order* from a real captured trace, not
  source-code order — Django's lazy evaluation can diverge from where a computation appears in the
  source. Technique: temporarily set a deliberately wrong bound to force Django to print the full
  captured-query list, then read the real breakdown before writing the final assertion.

- **Rule 7** (M5): every branch in every `test_func()` must be exercised by a test.

- **Rule 8** (M5; refined M8a, refined four times across M8b): honor a prior milestone's (or an
  earlier phase's) marked seam/extension point rather than working around it. **M8a:** use the
  general seam (e.g., a signal), not a specific one (e.g., one view), when multiple call sites need
  the same behavior. **M8b-i (a):** a stub's authoritativeness depends on whether it names an
  already-settled location or a not-yet-decided one. **M8b-i (b):** peer code sharing an
  authorization shape is a reuse target, not just prior-milestone-marked stubs. **M8b-ii (c):** the
  peer-code-seam discipline extends below the view/model level to helpers and already-filtered
  querysets within the same file. **M8b-iii (d):** additive, backward-compatible extension of a
  shared helper is a legitimate form of seam-honoring, and a named reference target in a prompt
  doesn't exhaust the seams worth auditing for.

- **Rule 9** (M7; scope-clarified M8a): the 5-state role matrix (anonymous/seeker/employer/
  admin/superuser-without-role → 302/403/403/200-or-403/403) applies to role-mixin-gated URLs.
  `LoginRequiredMixin`-only URLs get a different model: anonymous → redirect, any authenticated
  user → success, cross-user access → 404 at the query level.

- **Rule 10** (M7; extended M8a): paired-flag invariants (e.g., `is_suspended`/`is_active`) must be
  verified via observable behavior, not just asserted individually. M8a demonstrated this at 3
  layers simultaneously (application, database `CheckConstraint`, test) for
  `Notification.is_read`/`read_at`.

- **Rule 11** (M7): verify a file's existing content before any full-file `Write`, even when adding
  something new — extends to file/directory restructuring (package migrations).

- **Rule 12** (M7): avoid semantic overloading — distinct events/concerns get distinct
  models/functions/enum values/test classes, even under structural-similarity pressure to merge
  them (e.g., M8b-iii's 3 reports tested as 3 separate classes, not one parameterized class).

- **Rule 13** (M7): diagnose before fixing — a failing assertion or a coverage gap is signal
  demanding investigation, not noise to route around. Applied explicitly to coverage-report gap
  analysis in M8a and M8b-i: classify each uncovered line as genuinely new or pre-existing/
  out-of-scope before deciding whether to act on it.

- **Rule 14** (M7; corollary added M8a, corollary added M8b-iii): explicit template names must be
  the only resolvable lookup path. **M8a corollary:** the implicit fallback for a
  `ListView`/`DetailView` derives from the *model's* app_label, not the view's — cross-app views
  must check the fallback in the model's app specifically. **M8b-iii corollary:** this fallback
  mechanism doesn't exist at all for a plain `View` subclass — when a rule has no attachment
  mechanism for structural reasons, name the structural reason rather than performing a ritual
  check or silently skipping it.

- **Rule 15** (M7; refined and given a corollary in M8a; refined five times across M8b; refined six
  more times across M9 — the most active rule in the catalog): phase summaries, task-brief
  sketches, and even earlier rules within the same milestone must be independently re-verified
  before being relied on; a later phase's instructions do not automatically override an earlier
  phase's explicit rule. **M8a:** stub-era tests that pass without exercising their parameters can
  silently rot. **M8b-i:** prompts remain a verification target across every phase, not just at
  kickoff; a stub-era test can pass while its docstring is factually wrong ("silent-pass rot," a
  sibling of M8a's "silent-crash rot"); convention consistency is judged *per file*, not just per
  app. **M8b-ii:** session memory is not a source of truth any more than a prompt is — a phase's own
  STOP/verification criteria decide acceptance of pre-existing deliverables (confirmed as a
  reliably-handled discipline when it recurred in M8b-iii). **M8b-iii:** matching a codebase
  convention requires understanding *why* it exists, not just copying its surface shape into a
  context where the reason doesn't apply. **M9 (Phase 0):** milestone scope itself is a claim
  subject to audit findings, not a fixed constraint — Phase 0's security review surfacing
  SEC-06/SEC-07 legitimately expanded M9's stated scope rather than being deferred on principle.
  **M9 (Phase 4, curated-summary fidelity):** a curated summary derived from tool output can
  silently omit items even when the underlying total was correct — verify a summary's claimed count
  against the raw source before trusting a hand-written list of it (Phase 0's own audit table
  listed 10 gapped files when the real, always-correct total already covered 12). **M9 (Phase 5b-i,
  framework defaults vs. custom validation):** a framework default (Django's `CharField`
  `strip=True`) can make a custom validator's own raise branch unreachable via any normal input —
  verify against the framework's actual processing order, not just the custom code in isolation.
  **M9 (Phase 5b-i, distribution-of-effect):** when extending shared infrastructure with multiple
  existing consumers, verify each consumer's actual dependency on the specific behavior being
  changed before assuming a change is safe (or unsafe) — this prevents both unnecessary caution and
  silent breakage in an unexpected consumer. **M9 (Phase 5b-ii, ORM reverse-accessor semantics):**
  Django ORM reverse-accessor shape depends on the relationship type — a `OneToOneField` produces
  direct attribute access (raising if absent), not a `_set` manager the way a reverse `ForeignKey`
  does. Verify the relationship type against the actual model definition, never infer it from a
  field's name or from relationship-naming intuition. **M9 (Phase 5b-iii, framework version
  claims):** a prompt's claimed package version (e.g., "django-axes 6.x") is a claim, not a fact —
  verify the actual latest/installed version and its real API before writing any dependent
  configuration; a large version gap can mean a substantially different config surface even when
  key class names happen to survive unchanged.

- **Rule 16** (M7): nullable relationships and empty/blank fixture states require both populated-
  and empty-state test coverage, at both the model and template layers.

- **Rule 17** (M8a): ad-hoc smoke-test cleanup must be scoped to exactly what the script itself
  created (tracked via explicit PK capture), never a blanket filter-delete — the latter risks
  destroying real dev-DB data. **M9 note:** Phase 3's isolated smoke-test DB infrastructure is
  designed to make this rule's discipline unnecessary in practice (an isolated throwaway DB has
  nothing real to destroy), rather than replacing it outright — ad-hoc scripts that still target the
  dev DB directly must keep applying it.

- **Rule 18** (M8a): Django internal API behavior must be verified against the actual installed
  version/source, not assumed from general knowledge.

- **Rule 19** (M9 — command-truncation discipline): diagnostic commands with output limiters
  (`| head -N`, `| tail -N`, `--verbosity=0`, filtered greps, coverage `--skip-covered`, etc.)
  produce a partial view that can hide the full scope of a finding. When making decisions based on
  command output, verify against the untruncated output before acting. Truncation is a valid
  *exploration* tool but is not a source of truth for *verification*. If a truncated command's
  output surprises, re-run without truncation before concluding.

  *Codified in M9 Phase 1 based on M8b-ii Phase 3 evidence (`flake8 dashboard/ | head -40` masked
  ~60 pre-existing violations, briefly making it look like ~60 lines needed fixing when only ~10
  were actually introduced by that milestone).*

## Meta-Disciplines (not numbered rules — disciplines about how the rules get applied)

- **Rule-application-surface** (M8b-ii): rules apply where they have surface; forcing a rule's
  ritual verification onto a phase where the codebase creates no matching failure mode is Rule 15
  discipline in reverse — application as ritual, not risk mitigation.

- **Transparent architectural decisions** (M8b-iii): when a placement or design choice can't match
  an existing pattern, name the decision as fresh rather than implying a consistency that doesn't
  exist. Preserves an accurate ADR trail for future maintainers.

---

## Maintenance

When a future milestone adds a new rule or refines an existing one:

1. Update the relevant entry above (or add a new numbered rule) with the originating milestone
   noted.
2. The milestone's own completion summary should reference this file (e.g., "see
   `docs/rules_catalog.md` for the full cumulative catalog") rather than re-transcribing all 19+
   entries in full — a short "what's new this milestone" list is still appropriate there.
3. If a rule needs correcting (not just refining) because a past milestone's own statement of it
   was wrong, correct it here and note the correction — the same Rule 15 discipline that governs
   code and prompts also governs this catalog's own past entries.
