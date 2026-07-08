# M9 — Security Hardening + Refactoring — Completion Summary

**Milestone:** M9 (Security Hardening + Refactoring)
**Status:** ✅ Complete
**Duration:** Phase 0 (audit) → Phase 7 (this document), single continuous session, 2026-07-07
**Framework:** Django 5.2.15, Python 3.12; new dependencies: `python-magic==0.4.27`,
`argon2-cffi==25.1.0`, `django-axes==8.3.1`

---

## 1. What Was Built

M9 is a cleanup-and-hardening milestone, not a feature milestone: it pays down technical debt
deferred since M7/M8a/M8b and closes every real security gap M9's own Phase 0 audit found against
`docs/03_non_functional_requirements.md`'s NFR-SEC checklist. Operationally, three things changed for
anyone working in or running this codebase: (1) `accounts/services.py` is now a package split by
concern, with zero import-path changes for any of its 8 existing callers; (2) ad-hoc smoke testing
and automated tests both now run against fully isolated resources (a throwaway database via
`scripts/smoke_test_db.py`, and a throwaway `MEDIA_ROOT` for file uploads) instead of leaking into
the real dev database and `media/` directory; and (3) five real, previously-undocumented security
gaps are closed — passwords hash with Argon2, uploads are content-sniffed (not just extension-checked),
resumes/photos/logos are served through authenticated views instead of raw file URLs, the login
endpoint is rate-limited, and a missing `SECRET_KEY` now fails startup loudly instead of silently
running insecurely.

Concrete deliverables:

- `accounts/services.py` → `accounts/services/` package (4 modules: `__init__.py`, `auth.py`,
  `profile.py`, `moderation.py`) — zero importer changes across all 8 existing call sites
- Isolated smoke-test DB infrastructure (`scripts/smoke_test_db.py` + `docs/testing.md`)
- Line-length codified at 110 characters (`setup.cfg`), based on empirical measurement, not an
  arbitrary round number
- Rule 19 (command-truncation discipline) formalized as a numbered rule — the first new numbered
  rule since M7's original batch
- Coverage gap sweep: 12 files audited (not the 10 originally assumed), 106 missing lines classified
  under Rule 13, every single one closed with a targeted test — zero accepted gaps
- SEC-04: Argon2 as the primary password hasher, PBKDF2/BCrypt retained as fallbacks for existing hashes
- SEC-06: real content-type sniffing via `python-magic` added to both upload validators, additively
- SEC-07: 3 new authenticated file-download views (resume, profile photo, company logo), replacing
  direct `MEDIA_URL` access entirely, in both dev and production
- SEC-09: login rate limiting via `django-axes`, tracking username and IP independently
- SEC-11: `SECRET_KEY` now fails Django startup loudly if unset, instead of using an insecure fallback
- MEDIA_ROOT test isolation (Phase 6.5 scope extension) — 336 accumulated test-fixture files (1.4MB)
  removed from the real dev `media/` directory, and test runs now write to a throwaway temp directory
- `docs/security_review.md`, `docs/deferred_work.md` (new), `docs/rules_catalog.md` (extended)
- **614/614 tests passing**, up from the 518 baseline M9 inherited from M8b (+96)

## 2. Architecture Decisions (ADRs)

Security-specific ADRs (SEC-04, SEC-06, SEC-07, SEC-09, SEC-11) are documented in full in
**`docs/security_review.md` §3** and are not restated here. The six M9-specific, non-security ADRs
follow.

### Decision: `accounts/services.py` split into a package via `__init__.py` re-export
- **Context:** the file spanned 3 concerns (verification, profile, moderation) in one 403-line
  file — deferred since M7, reaffirmed in M8a's own completion summary (which undercounted it as "2
  concerns," a Rule 15 catch made in this milestone's own Phase 0).
- **Options considered:** (1) leave it as one file; (2) split by concern into a package, with
  `__init__.py` re-exporting every public name so all 8 existing importers need zero changes; (3)
  split and update all 8 importers to the new submodule paths.
- **Choice:** (2).
- **Rationale:** a package with a re-exporting `__init__.py` is completely transparent to existing
  `from accounts.services import X` callers — Python doesn't distinguish "imported from a module" vs
  "imported from a package's `__init__.py`" at the call site. This achieves the reorganization goal
  with zero risk to the 8 existing importers and zero test changes.
- **Consequence / trade-off:** the module-level `logger` object required special care — two tests in
  `dashboard/tests/test_admin_services.py` patch `"accounts.services.logger.info"` directly; the
  `__init__.py` re-export had to include `logger` by reference (not by re-creating it) so the patched
  object is identical, verified by direct identity check (`is`) before relying on it.

### Decision: isolated smoke-test DB via a lightweight context manager, not docker-compose
- **Context:** ad-hoc smoke tests throughout M7/M8a/M8b ran against the real dev database, requiring
  careful, error-prone manual cleanup (Rule 17) every time.
- **Options considered:** (1) a heavier docker-compose-based isolated Postgres instance; (2) a small
  context manager wrapping Django's own `connection.creation.create_test_db()`/`destroy_test_db()`;
  (3) leave the discipline as manual Rule 17 cleanup.
- **Choice:** (2).
- **Rationale:** Django already ships the exact machinery needed (used internally by `manage.py
  test`) — wrapping it in a small, reusable context manager requires no new infrastructure, no new
  service to run, and works identically whether invoked as an importable module or a
  `manage.py shell -c` one-liner. A heavier docker-compose setup would solve the same problem with
  substantially more moving parts for a project at this scale.
- **Consequence / trade-off:** this is genuinely new, first-of-its-kind infrastructure in the
  project (first script under `scripts/`) — validated with a real, non-synthetic consumer one phase
  later (Phase 5a's Argon2 backward-compatibility check), confirming the seam was worth building
  before demand existed for it, not just built and left theoretical.

### Decision: line-length codified at 110, not 100
- **Context:** every milestone since M5 had independently observed and re-verified an "empirical
  ~100-char convention" for acceptable line length, without ever codifying a real number in a config
  file.
- **Options considered:** (1) codify at 100 (the number every prior milestone's notes had informally
  cited); (2) measure the actual codebase precisely and codify whatever that measurement supports.
- **Choice:** (2) — measurement showed a real max of 110 characters across all 118 project `.py`
  files (excluding migrations), with only 68 lines exceeding 100 across 30 files and zero exceeding
  110.
- **Rationale:** codifying at 110 makes the entire existing codebase pass with zero code changes,
  fully satisfying "verify entire codebase passes under codified rules" without any mechanical
  rewrite risk. Codifying at 100 (the previously-assumed number) would have left 68 real violations
  needing fixes or `# noqa` markers for no clear benefit.
- **Consequence / trade-off:** none identified — `flake8 . --select=E501 --count` confirmed exactly
  0 violations project-wide immediately after codification.

### Decision: Rule 19 (command-truncation discipline) formalized as a numbered rule
- **Context:** M8b-ii's Phase 3 discovered that a truncated `flake8 dashboard/ | head -40` command
  masked the true scope of a finding; this was documented as an "operational discipline," not a
  numbered rule, with the decision on formalization explicitly deferred to M9.
- **Options considered:** (1) leave it as an informal operational note indefinitely; (2) formalize
  it as Rule 19.
- **Choice:** (2).
- **Rationale:** the discipline had already proven its value once (M8b-ii) and generalizes cleanly to
  any diagnostic command with an output limiter — promoting it gives it the same weight and
  discoverability as the other 18 rules, rather than leaving it as a one-off note likely to be
  forgotten.
- **Consequence / trade-off:** none — this is the first new numbered rule since M7's original batch
  (Rules 9–18), establishing a precedent that operational disciplines can graduate to numbered-rule
  status once proven, rather than the rule set being considered closed.

### Decision: M9 scope extended for SEC-07's authenticated file-download views
- **Context:** M9 was framed as a "cleanup milestone" with an explicit "no new views" restriction;
  SEC-07's proper remediation (resumes/photos/logos exposed via unauthenticated direct file URLs)
  requires exactly that — 3 new views and 3 new URLs.
- **Options considered:** (1) hold the scope line and defer SEC-07 to M10; (2) extend M9's scope
  for this one remediation, since it addresses a real, live data-exposure issue (resumes carry PII);
  (3) document the gap as permanently accepted.
- **Choice:** (2), decided explicitly by the user at the close of Phase 0 and codified as a Rule 15
  refinement ("milestone scope itself is a claim subject to audit findings, not a fixed constraint").
- **Rationale:** an unauthenticated, enumerable download path to files containing real personal data
  is a live vulnerability, not a stylistic inconsistency — deferring a genuine data-exposure issue to
  preserve a scope label would be the wrong trade-off, and the remediation is narrow (exactly 3 views
  serving 3 existing file fields, nothing broader).
- **Consequence / trade-off:** Phase 5b-ii became the largest single sub-phase in M9 (3 new views, 3
  new URLs, 6 template edits, 18 new tests) — a deliberate, explicitly-decided exception to the
  milestone's own stated restriction, not scope creep.

### Decision: Phase 6.5 scope extension for MEDIA_ROOT test isolation
- **Context:** Phase 6's own documentation-verification pass surfaced that every test run all
  session (and, by extension, every prior milestone's test runs) had been writing real files into the
  actual dev `media/` directory — 336 files, 1.4MB accumulated, with zero test-time isolation for
  file storage anywhere in settings.
- **Options considered:** (1) document the finding in `docs/deferred_work.md` and defer the fix to
  M10; (2) fix it immediately as a small, additional Phase 6.5, so M9's own completion summary
  documents a genuinely fixed state rather than a documented-but-still-broken one.
- **Choice:** (2).
- **Rationale:** the fix is small (one settings block, mirroring the exact `sys.argv`-gated pattern
  already established for `AXES_ENABLED` one phase earlier), self-contained, and directly related to
  M9's own test-infrastructure theme (Phase 3's isolated database, Phase 6.5's isolated filesystem) —
  closing it now avoids M9's completion summary describing a "fixed" security/quality posture while a
  freshly-discovered, easily-fixed infrastructure gap sits open one phase away.
- **Consequence / trade-off:** none identified — verified at the filesystem level (not just by
  reading the settings change) that dev `media/` stays empty across a full test run while a real,
  populated temp directory appears under `/tmp/`, confirming the redirect genuinely works rather than
  just looking correct on paper.

Full rules catalog with every M9 refinement marked → **`docs/rules_catalog.md`**.
Full security posture and all 5 security ADRs → **`docs/security_review.md`**.
Full consolidated deferrals list → **`docs/deferred_work.md`**.

## 3. Bugs Caught (and Why That Matters)

**M9's real-event count is comparable to M7's (11) and M8a's (11), but the shape is different again
from M8b's.** M8b's events were dominated by discovery-during-audit and prompt-vs-codebase mismatches
because it built new features on already-mature infrastructure. M9's events are dominated by
**sketch-vs-reality mismatches at the API/framework/naming granularity** — invented constant names,
wrong field names, stale package-version assumptions, framework documentation that doesn't match
framework behavior — plus, notably, **three instances of self-caught test-writing mistakes**, a
category that hadn't previously needed its own name until Phase 5b-iii's Rule 4 refinement made it
explicit. This reflects M9's actual scope: auditing and correcting existing infrastructure, and
integrating four new third-party dependencies (`argon2-cffi`, `python-magic`, `django-axes`, and
reusing `django-environ`'s existing fail-loud behavior), rather than building anything new from
scratch.

1. **`accounts/services.py`'s concern count was itself miscounted by a prior milestone** (Phase 0)
   - *How discovered:* M8a's own completion summary described the file as spanning "2 concerns
     (verification, moderation)"; reading the actual file during Phase 0's audit found 3
     (verification, profile completion, moderation).
   - *Root cause:* a prior milestone's own summary undercounted its subject.
   - *Fix:* Phase 2's package split used the correct 3-way split (`auth.py`, `profile.py`,
     `moderation.py`).
   - *Lesson:* Rule 15 applies to a prior milestone's own completion-summary claims about the
     codebase, not just to task-brief sketches.

2. **M8b's carried-forward coverage-debt list undercounted the real gap by more than 3×** (Phase 0)
   - *How discovered:* M8b's own deferred-work note cited "3 files" of pre-existing coverage debt;
     a fresh `coverage report` during Phase 0 found 10 files and 85 missing lines.
   - *Root cause:* the M8b-era note was itself a curated summary of a larger underlying finding,
     and the curation had dropped detail rather than aggregating it.
   - *Fix:* Phase 4 (see event #9 below) later found the real number was 12 files — this
     Phase 0 finding was itself still an undercount, corrected one phase later.
   - *Lesson:* a curated list surviving across multiple milestones compounds its own staleness each
     time it's copied forward without re-verification.

3. **The "100-char" line-length convention, re-cited by every milestone since M5, was itself never
   directly measured** (Phase 0)
   - *How discovered:* an initial *byte-counting* scan (before Phase 1) falsely reported lines up to
     191 characters and 131–150 violations — contaminated by multi-byte UTF-8 `═══` box-drawing
     comment separators inflating byte counts. A corrected, Unicode-aware character count found the
     real max was 110, with only 68 lines over 100.
   - *Root cause:* five milestones' worth of informal "~100 chars, confirmed unrelated" notes had
     never been backed by an actual precise measurement — the number had become received wisdom.
   - *Fix:* Phase 1 codified 110 in `setup.cfg`, backed by the corrected measurement.
   - *Lesson:* a claim repeated and re-confirmed across many milestones is not the same as a claim
     ever actually verified — and a measurement script's own methodology (byte vs. character
     counting) is itself a Rule 15 target.

4. **SEC-06/SEC-07/SEC-09's real severity was larger than a surface reading of the NFR checklist
   suggested** (Phase 0)
   - *How discovered:* direct code inspection of `accounts/validators.py`, `jobportal/urls.py`'s
     media-serving block, and a repo-wide grep for rate-limiting packages, rather than trusting
     `docs/03`'s checklist item descriptions at face value.
   - *Root cause:* the NFR checklist describes intended behavior; nothing had previously verified
     the code actually matched it.
   - *Fix:* all three gaps closed in Phase 5 (5b-i, 5b-ii, 5b-iii respectively).
   - *Lesson:* an NFR checklist item's *description* and its *implementation status* are two
     different claims — verify the second independently of trusting the first.

5. **A code sketch's `send_verification_email` signature would have broken every call site** (Phase 2)
   - *How discovered:* Phase 2's own signature-verification step (mandated by the task brief) checked
     the sketch's proposed `def send_verification_email(*, user):` against the real code and its 2
     real call sites (`accounts/views.py:38,81`) — both call it positionally with 2 arguments,
     `(user, request)`.
   - *Root cause:* the sketch simplified the signature without checking real call sites.
   - *Fix:* preserved the real, verbatim signature during the package split.
   - *Lesson:* following a sketch's signature literally would have raised `TypeError` at both call
     sites and silently dropped the `request` parameter the function needs to build the verification
     URL.

6. **The same sketch's `recalculate_profile_completion` signature had the identical class of error**
   (Phase 2)
   - *How discovered:* the same verification step, checked against 9 real call sites this time
     (7 in `accounts/views.py`, 2 in `accounts/tests/test_profile.py`).
   - *Root cause:* same as event #5 — a sketch simplifying a real signature without checking usage.
   - *Fix:* preserved the real `recalculate_profile_completion(profile)` signature.
   - *Lesson:* one wrong-signature catch in a code sketch is a signal to re-check every other
     signature in the same sketch, not an isolated incident.

7. **`destroy_test_db()`'s `old_database_name` parameter has counter-intuitive semantics** (Phase 3)
   - *How discovered:* read Django's actual `destroy_test_db()` source before writing the smoke-test
     context manager, rather than assuming from the parameter's name.
   - *Root cause:* the parameter name suggests "the name of the database being destroyed," but it's
     actually "the name to *restore* the connection to *after* destroying the test database" — the
     test database's own name is read internally from the connection's current settings.
   - *Fix:* the context manager captures the pre-test database name *before* calling
     `create_test_db()`, then passes that captured name to `destroy_test_db()`.
   - *Lesson:* a framework parameter's name is a claim about its semantics, not a guarantee — verify
     against source when the stakes of getting it wrong are "silently corrupts the wrong database
     connection."

8. **The smoke-test script's own self-test failed when invoked the "obvious" way** (Phase 3)
   - *How discovered:* ran `python scripts/smoke_test_db.py` directly (Rule 4 — verify by running
     it, not by inspection) and got `ModuleNotFoundError: No module named 'jobportal'`.
   - *Root cause:* direct script invocation puts the script's own directory on `sys.path`, not the
     project root — `python -m scripts.smoke_test_db` (module form) is required instead.
   - *Fix:* documented the correct invocation in both the script's own comment and `docs/testing.md`.
   - *Lesson:* a script's own self-test is only as good as the invocation form it's actually run
     with — verify the documented usage, not just that the code is logically correct.

9. **Phase 0's own coverage audit undercounted the gap by 2 more files than its own reported total**
   (Phase 4)
   - *How discovered:* Phase 4's own fresh audit re-derived the coverage numbers from scratch and
     found `jobs/models.py:127` and `jobs/services.py:43` (1 line each) were part of the real,
     already-correct 85-line *total* Phase 0 reported, but never individually named in Phase 0's own
     10-file table.
   - *Root cause:* a curated summary can under-represent its own total's composition even when the
     total number itself was accurate — an aggregate figure and an itemized list of it are two
     different claims.
   - *Fix:* Phase 4 expanded its own scope to 12 files, closing both previously-unlisted gaps.
   - *Lesson:* codified as a Rule 15 refinement — verify a summary's itemization against the raw
     source it claims to summarize, not just its headline total.

10. **`ExperienceForm.clean()` needed its own test despite being a near-identical twin of
    `EducationForm.clean()`** (Phase 4)
    - *How discovered:* a coverage recheck after closing `EducationForm.clean()`'s gap showed
      `ExperienceForm.clean()` — a structurally identical, independently-defined method on a
      different class — still uncovered.
    - *Root cause:* an assumption that "the same validation shape, tested once, is tested everywhere
      it appears" — false, since each class defines its own method.
    - *Fix:* added `ExperienceFormTests` alongside the existing `EducationFormTests`.
    - *Lesson:* Rule 12 (distinct concerns get distinct tests) applies even when two concerns are
      structurally near-identical — a shared *shape* is not a shared *test*.

11. **Django's `CharField(strip=True)` default made three separate custom validators' own raise
    branches unreachable via any real form submission** (Phase 4, recurring in Phase 6.5's own
    `docs/rules_catalog.md` update as a named Rule 15 refinement)
    - *How discovered:* a coverage recheck showed `ApplicationStatusForm.clean_new_status()`,
      dashboard's shared `_validate_reason()` helper, and `JobCategoryForm.clean_name()` all had
      unreachable raise branches; direct experimentation in a shell confirmed each field's `CharField`
      strips whitespace *before* the `required=True` check runs, so a whitespace-only submission is
      caught by Django's own built-in validation before the custom `clean_<field>()` method ever
      executes.
    - *Root cause:* a framework default operating "upstream" of custom validation code, silently
      making that code defense-in-depth rather than the primary guard it appeared to be.
    - *Fix:* each defensive branch was tested by calling the underlying function/method directly
      (bypassing `full_clean()`), rather than accepted as an untestable gap.
    - *Lesson:* codified as a Rule 15 refinement — verify a custom validator's reachability against
      the framework's actual field-level processing order, not just the custom code read in
      isolation.

12. **Three self-caught test-writing mistakes surfaced Rule 4's own limits, refining it** (Phase 4,
    formative for Phase 5b-iii's later refinement)
    - *How discovered:* running every new test and reading failures carefully rather than assuming a
      failing assertion meant the underlying code was wrong: (a) a `remember_me` test asserted on
      `get_expiry_age()` expecting 0, when Django's real session API returns
      `SESSION_COOKIE_AGE` for that sentinel value — the correct check is
      `get_expire_at_browser_close()`; (b) a `RedirectAfterLoginView` test used `assertRedirects()`,
      which follows the full redirect chain and failed on an unexpected *second* redirect
      (`dashboard:home`'s own role-based routing) — fixed to check `status_code`/`url` directly
      without following; (c) `jobs/views.py:174` was initially misdiagnosed as a guard-*triggered*
      branch when it's the guard-*passed* success branch of `JobCreateView.get()` — caught only
      because coverage still flagged it after an initial round of tests.
    - *Root cause:* three distinct mistakes in test authorship, none in application code.
    - *Fix:* all three corrected by investigating the actual framework/application behavior before
      adjusting the test.
    - *Lesson:* this pattern — investigate before adjusting an assertion — recurred once more in
      Phase 5b-iii with higher stakes (a security-behavior test), prompting its formal Rule 4
      refinement at that point.

13. **A security-fix sketch invented plausible-sounding setting names that don't exist** (Phase 5b-i)
    - *How discovered:* Phase 0's own validators audit had already confirmed the real setting names
      (`settings.MAX_IMAGE_UPLOAD_SIZE_MB`, `settings.MAX_RESUME_UPLOAD_SIZE_MB`); the Phase 5b-i
      task sketch referenced `MAX_IMAGE_SIZE`/`MAX_RESUME_SIZE` instead.
    - *Root cause:* a sketch author's plausible-sounding guess rather than a verified name.
    - *Fix:* used the real setting names throughout the validator extension.
    - *Lesson:* consistent with the whole session's Rule 15 pattern — a sketch's invented name is
      indistinguishable from a real one until checked.

14. **Cross-file test-fixture verification prevented both over-caution and under-caution before
    writing any validator code** (Phase 5b-i)
    - *How discovered:* before adding real content-sniffing, every existing test that uploads a
      resume/logo/photo was individually checked against real `python-magic` output — not assumed
      safe, and not assumed broken.
    - *Root cause:* n/a — this is a discipline applied proactively, not a bug found reactively.
    - *Fix:* found that 2 existing test files' fixture bytes were realistic enough to pass unchanged,
      1 file's test only exercised a size check that runs before content-sniffing (unaffected by
      construction), and only the milestone's own newly-written validator tests (using a `.size`-only
      fake object) needed rewriting to real file objects.
    - *Lesson:* codified as a Rule 15 refinement — verify each existing consumer's actual dependency
      on the specific behavior being changed, rather than either rewriting everything defensively or
      assuming nothing is affected.

15. **A sketch's `employer_profile.company_set` assumption would have crashed on first real
    invocation** (Phase 5b-ii)
    - *How discovered:* reading `companies/models.py` directly before writing the resume-download
      view's employer-access check found `Company.employer_profile` is a `OneToOneField` with
      `related_name="company"` (singular) — not a `ForeignKey` with a `company_set` manager, as the
      sketch assumed.
    - *Root cause:* the sketch inferred relationship semantics from a plausible-looking name rather
      than checking the actual model field type.
    - *Fix:* used the established codebase convention (`hasattr(employer_profile, "company")`,
      already used identically in `JobCreateView._guard()`) instead.
    - *Lesson:* the single most severe sketch error caught in M9 — `employer_profile.company_set`
      would have raised `AttributeError` on the very first employer attempting a resume download,
      not a subtle behavioral difference. Codified as a Rule 15 refinement: Django ORM
      reverse-accessor shape depends on the relationship type, and must be verified against the
      actual model definition.

16. **A sketch used bare string literals for role comparisons where the codebase convention is enum
    members** (Phase 5b-ii)
    - *How discovered:* checked existing `user.role ==` comparisons throughout `accounts/services.py`
      before writing the new views' access-control checks.
    - *Root cause:* `User.Role.ADMIN`'s value happens to equal the string `"admin"` (Django
      `TextChoices` values are plain strings), so a bare-string comparison would have worked — but it
      doesn't match this codebase's established convention.
    - *Fix:* used `User.Role.ADMIN`/`User.Role.EMPLOYER` throughout, matching convention.
    - *Lesson:* a "would technically work" sketch detail is still worth correcting for
      refactor-safety and consistency, even when it wouldn't have caused an actual bug.

17. **A coverage gap in `companies/views.py` was a false alarm caused by too-narrow a test
    selection** (Phase 5b-ii)
    - *How discovered:* a coverage run scoped to only `accounts.tests companies.tests` showed
      `CompanyManageView.get()` uncovered; investigating (rather than writing a redundant new test)
      found the real coverage came from `jobs.tests.test_employer_views`'s
      `assertRedirects()`, which *follows* the redirect chain into a real GET on that exact view —
      a cross-app test dependency the narrow selection excluded.
    - *Root cause:* `assertNumQueries`/`assertRedirects`-style test-selection artifacts can make a
      genuinely-covered line look uncovered if the covering test lives in a different app's test
      module.
    - *Fix:* re-ran with the cross-app test file included and confirmed a genuine 100%; no new test
      written.
    - *Lesson:* Rule 4 discipline extended to coverage measurement itself — verify a suspected gap
      against a broader test selection before concluding it's real and writing a redundant test.

18. **A security-package sketch assumed a stale major version, three versions behind current** (Phase
    5b-iii)
    - *How discovered:* checked `pip index versions django-axes` before installing anything — latest
      stable is 8.3.1; the task sketch assumed "6.x."
    - *Root cause:* a sketch author's assumption about a fast-moving dependency's current state.
    - *Fix:* installed 8.3.1 and verified every referenced API (class names, settings) against the
      actual installed source before writing configuration.
    - *Lesson:* consistent with the whole session's recurring version-staleness pattern — a
      dependency's assumed version is a claim requiring verification, especially across a 2+ major
      version gap where breaking API changes are plausible.

19. **A security package's own documentation contradicts its actual behavior** (Phase 5b-iii)
    - *How discovered:* triggered a real lockout directly in a shell before writing any tests, rather
      than trusting `AxesMiddleware`'s own docstring (which claims lockouts return "403 Forbidden").
    - *Root cause:* the docstring is simply outdated/wrong for the installed version — the real code
      path uses `settings.AXES_HTTP_RESPONSE_CODE` (default `429`).
    - *Fix:* wrote all lockout-related tests against the empirically-observed 429, and documented the
      discrepancy directly in `test_axes.py`'s own module docstring for future maintainers.
    - *Lesson:* Rule 15/18 discipline (verify framework behavior against actual source/observed
      behavior) extends to a third-party package's *own* documentation — even official docstrings
      are a claim, not a guarantee, when the stakes are a security-relevant status code.

20. **A test's own first-draft assertion was wrong, and the investigation — not the fix — is the
    real lesson** (Phase 5b-iii, the formative event for this milestone's Rule 4 refinement)
    - *How discovered:* a test named (at the time) `test_failures_tracked_per_username` asserted that
      a 5th failed login against a *different* username from the same IP should return 200 (not
      locked out) — it failed with 429 instead.
    - *Root cause:* the test's own premise was wrong, not `django-axes`'s behavior:
      `AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]` deliberately tracks both dimensions
      *independently*, so a single IP cycling through usernames correctly still trips the IP-side
      counter — exactly the anti-credential-stuffing protection this configuration exists for.
    - *Fix:* renamed the test to `test_lockout_by_ip_survives_username_rotation`, rewrote its
      assertion to expect 429, documented the wrong-then-corrected reasoning in its own docstring,
      and added the mirror-image test (same username, rotating IPs) to complete the lockout-scope
      coverage.
    - *Lesson:* codified as this milestone's Rule 4 refinement — when a test assertion fails against
      observed behavior, the correct response is to investigate which one is wrong, not to adjust the
      assertion until the test passes. A loosened assertion produces a green test that proves nothing
      about the guarantee it was meant to verify — in this case, it would have silently weakened a
      real security property instead of confirming it.

21. **A pre-existing test-isolation gap surfaced only because a later phase's own verification step
    looked at the filesystem, not just the test output** (Phase 6)
    - *How discovered:* Phase 6's routine `find . -newer <file>` check (done to confirm only the
      intended documentation files had changed) turned up dozens of unexpected `media/` file
      writes — investigating further found 336 accumulated files (1.4MB) with zero test-time
      `MEDIA_ROOT` isolation configured anywhere, meaning every test run all session (and,
      implicitly, every prior milestone's) had been polluting the real dev media directory.
    - *Root cause:* Django's transactional test-database isolation is automatic and easy to take for
      granted; file-storage isolation is not automatic and requires explicit configuration that had
      never been added.
    - *Fix:* closed immediately as Phase 6.5 (see ADR above) rather than merely documented and
      deferred.
    - *Lesson:* test isolation is a multi-resource concern — verifying "the tests pass" is not the
      same as verifying "the tests don't have side effects on real state." Each resource a test suite
      touches (database, filesystem, cache, external services, session state) needs its own explicit
      isolation check, not just the one Django's own defaults happen to provide automatically.

**Rule 15 discipline was load-bearing throughout — at least 14 distinct catches across M9's 7 phases
plus the Phase 6.5 extension**, the most Rule-15-active milestone since M8b. Every catch prevented
either a real runtime bug (events #5, #6, #15), a security-relevant misconfiguration (events #13,
#18, #19), a wasted/redundant test-writing effort (events #10, #17), or a documentation/summary
drift compounding across milestones (events #1, #2, #3, #9).

## 4. Codified Project Rules

All 19 codified rules, with every M9 refinement marked, live in **`docs/rules_catalog.md`** as the
authoritative source — this section references specific changes rather than restating the catalog.

M9's contributions to the catalog:

- **Rule 4** gained its Phase 5b-iii test-writing refinement: when a test assertion fails against
  actual behavior, investigate which one is wrong before adjusting anything — do not loosen an
  assertion to match an unexplained observation.
- **Rule 8** gained its Phase 6.5 condition-consolidation refinement: when multiple configuration
  adjustments share a triggering condition, consolidate them into one conditional block rather than
  repeating the condition — duplicated conditions are a sign the codebase is treating one
  mode-activation concept as several independent ones.
- **Rule 15** gained 5 distinct new refinements across M9 — Phase 0's "milestone scope is a claim
  subject to audit findings, not a fixed constraint," Phase 4's "verify a curated summary's
  itemization against its own raw source," Phase 5b-i's "framework defaults can make custom
  validators unreachable" and "verify each consumer's actual dependency before assuming a change is
  safe or unsafe," Phase 5b-ii's "ORM reverse-accessor shape depends on relationship type, verify
  against the model definition," and Phase 5b-iii's "a claimed package version is a claim, not a
  fact, verify the actual installed API."
- **Rule 19** was formalized this milestone (Phase 1) — command-truncation discipline, promoted from
  an M8b-ii operational note to a numbered rule, establishing that operational disciplines can
  graduate to full rule status once proven rather than the rule set being permanently closed at 18.

## 5. Metrics Delta

| Metric | Before M9 | After M9 | Delta |
|---|---|---|---|
| Total tests | 518 | 614 | +96 |
| Coverage overall | 96% | 99%¹ | +3% |
| Coverage on M9-touched files | variable | 100% | new |
| Full-suite runtime | ~315s (M8b-era measurement) | ~85–95s (M9-era measurements; system-load dependent, not attributed to a deliberate optimization) | variable, not a controlled comparison |
| flake8 status | clean (no codified threshold) | clean at a codified 110-char threshold | codified |
| Numbered rules | 18 | 19 | +1 (Rule 19) |
| New dependencies | — | 3 (`python-magic`, `argon2-cffi`, `django-axes`) | +3 |
| `accounts/services` structure | 1 file | 4 modules (package) | reorganized |
| New views | — | 3 (SEC-07 downloads) | +3 |
| New URLs | — | 3 | +3 |
| NFR-SEC status | 8 met / 1 mostly / 1 partial / 2 gap | 11 met / 1 met-by-inspection-only (SEC-12) | 5 items improved to fully met |
| New docs | — | 3 (`security_review.md`, `deferred_work.md`, `testing.md`) + 1 extended (`rules_catalog.md`) | +3 new |
| Test-fixture files removed from dev `media/` | — | 336 files (1.4MB) | cleaned |

¹ *Verified via a fresh full-project coverage run during Phase 7 itself (2210 statements, 8 missing,
99%), not carried forward from Phase 4's own measurement. Only `jobportal/asgi.py` and
`jobportal/wsgi.py` remain sub-100% — both deployment entrypoints never exercised by the test suite
by design. Even `jobportal/urls.py` reached 100% this milestone, since Phase 5b-ii's SEC-07 removal
of the dev-only media-serving conditional eliminated its one previously-uncovered branch.*

## 6. FR/NFR Traceability Matrix

| NFR-SEC | Requirement | Implementation | Test |
|---|---|---|---|
| NFR-SEC-04 | Password hashing (Argon2) | `jobportal/settings/base.py` `PASSWORD_HASHERS` | verified directly in a shell; Phase 3's isolated-test-DB infra used for backward-compat check |
| NFR-SEC-06 | Upload content-type validation | `accounts/validators.py::_get_file_mime_type` + both validators | `accounts/tests/test_validators.py` (13 tests, 100%) |
| NFR-SEC-07 | Controlled file downloads | `accounts/views.py::ResumeDownloadView`/`ProfilePhotoView`, `companies/views.py::CompanyLogoView` | `accounts/tests/test_download_views.py` + `companies/tests/test_views.py::CompanyLogoViewTests` (18 tests, 100%) |
| NFR-SEC-09 | Login rate limiting | `django-axes` config, `jobportal/settings/base.py` + `dev.py` | `accounts/tests/test_axes.py` (9 tests, 100%) |
| NFR-SEC-11 | SECRET_KEY fail-loud | `jobportal/settings/base.py` `SECRET_KEY = env("SECRET_KEY")` | verified directly via a real `.env` removal/restoration in a shell |

Full item-by-item status for all 12 NFR-SEC items (including the 7 that required no M9 change) →
**`docs/security_review.md` §2**.

## 7. Deferred Work

Full consolidated list, organized by target milestone, with a rationale table → **`docs/deferred_work.md`**.

Brief summary:

- **M10 deployment items:** Docker Compose config, nginx `MEDIA_URL` restriction, production
  `ALLOWED_HOSTS`, a deployment guide, and SEC-12's first live (not just code-inspection) verification.
- **Post-viva enhancements:** async email delivery, HTML email templates, X-Sendfile/X-Accel-Redirect
  file-serving optimization, chart interactivity, advanced report export formats, a shared
  color-token approach for chart/badge consistency.
- **Explicitly out of scope:** payment processing, real-time chat, native mobile apps, ML-based
  resume screening, third-party job-board integrations, video interviews, multi-language content.

## 8. Demo Script for Viva

| # | Action | Expected Result | Demonstrates |
|---|---|---|---|
| 1 | Attempt login with the wrong password 4 times | Generic "invalid credentials" error each time, no lockout | SEC-09 below-threshold behavior |
| 2 | 5th failed attempt | HTTP 429, "too many attempts" — locked out | SEC-09 lockout |
| 3 | Log in as admin, open Django admin → Axes → Access Attempts, click Reset | Lockout cleared | SEC-09 admin recovery |
| 4 | Log in as a job seeker, upload a resume via their profile | Upload succeeds | Baseline upload flow |
| 5 | Copy the resume's download URL, open it in a private/incognito window | 302 redirect to login | SEC-07 anonymous access blocked |
| 6 | Log in as a *different* job seeker in that window, retry the URL | 404, not 403 | SEC-07 + Rule 9 discipline (no PK enumeration signal) |
| 7 | Log in as the employer whose job that seeker applied to | Resume downloads successfully | SEC-07 legitimate employer access |
| 8 | Attempt to upload a Windows executable renamed to `resume.pdf` | Validation error — rejected | SEC-06 real content sniffing, not just extension check |
| 9 | Register a new user, inspect their stored password hash (e.g. via shell) | Hash begins `argon2$argon2id$...` | SEC-04 |
| 10 | Show `jobportal/settings/base.py`'s `SECRET_KEY` line | No fallback default present | SEC-11 |
| 11 | Open `docs/security_review.md` | Full 12-item NFR-SEC posture, all 5 remediation ADRs | Documentation completeness |
| 12 | Run `python manage.py test accounts.tests.test_axes -v 2` live | 9/9 pass, demonstrating the rate-limiting guarantee under direct observation | Live proof, not just a claim |

## 9. What's Next (M10 handoff)

- M10 is the final milestone: documentation polish, deployment, and viva preparation — no new
  feature or security work is anticipated based on M9's own findings.
- All 19 rules, with every M9 refinement, are the operative reading for M10 — no grace period.
- Three reference documents are now the authoritative sources for their respective concerns:
  `docs/rules_catalog.md` (cumulative discipline), `docs/security_review.md` (security posture),
  `docs/deferred_work.md` (everything deferred and why). Future milestones should extend these
  rather than re-summarizing them inline.
- `docs/deferred_work.md`'s M10 section names concrete candidates explicitly — a deployment guide,
  Docker Compose config, nginx configuration, and SEC-12's first live verification are the most
  natural starting points.
- Estimated M10 effort: 2–3 focused sessions, given the primarily-documentation/deployment nature of
  the remaining scope.

**M9 COMPLETE.**
