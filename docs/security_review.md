# Security Review

**Reviewed against:** `docs/03_non_functional_requirements.md` — NFR-SEC-01 through NFR-SEC-12
**Date reviewed:** 2026-07-07 (M9 Phase 0 audit; remediated in M9 Phase 5)
**Reviewer scope:** M9 Phase 0 audit + M9 Phase 5 (5a config-level, 5b-i/ii/iii code-level) remediation
**Status:** Living document — update whenever a future milestone touches security-relevant code or NFR-SEC's own checklist changes.

---

## 1. Executive Summary

Before M9, this project's 12-item NFR-SEC checklist stood at 8 fully met, 1 mostly met, 1 partially
met, and 3 not met — the 3 gaps (SEC-06, SEC-07, SEC-09) and the 2 partial items (SEC-04, SEC-11)
were identified during M9 Phase 0's audit, not previously tracked anywhere. M9 Phase 5 closed all
five: Argon2 became the primary password hasher with PBKDF2 retained for existing hashes (SEC-04);
resume/logo/photo uploads gained real content-type sniffing via `python-magic`, not just extension
checks (SEC-06); resumes, profile photos, and company logos are now served exclusively through
authenticated, permission-checked views instead of direct `MEDIA_URL` access (SEC-07); `django-axes`
now rate-limits the login endpoint by username and IP independently (SEC-09); and a missing
`SECRET_KEY` now fails Django startup loudly instead of silently falling back to an insecure default
(SEC-11). All five remediations are covered by targeted tests (repeated Rule 4/15 discipline —
verified empirically before writing config, not assumed from package documentation or task-brief
sketches) and the full regression suite grew from 605 to 614 passing tests across this remediation
work alone (M9 overall: 518 → 614, +96). After M9, the checklist stands at **11 of 12 items fully
met**, with SEC-12 (production HTTPS/HSTS enforcement) already implemented in `jobportal/settings/prod.py`
but necessarily unverifiable outside an actual production deployment — noted below as the one item
whose "MET" status rests on code inspection rather than a live-environment test.

## 2. Item-by-Item Status

### NFR-SEC-01 — CSRF protection
**Status:** ✅ MET
**Implementation:** `django.middleware.csrf.CsrfViewMiddleware` in `MIDDLEWARE` (`jobportal/settings/base.py`), Django's default enforcement across all POST forms.
**Test evidence:** implicit — every POST-based test in the suite (600+) uses Django's test client, which supplies a valid CSRF token; no view disables CSRF protection anywhere (confirmed via repo-wide grep for `csrf_exempt`).
**Notes:** unchanged since M9 Phase 0 audit.

### NFR-SEC-02 — XSS auto-escaping
**Status:** ✅ MET
**Implementation:** Django's default template auto-escaping; zero uses of the `|safe` filter or `mark_safe()` anywhere in the codebase (confirmed via grep in Phase 0 and re-confirmed unchanged by M9's own template edits in Phase 5b-ii).
**Test evidence:** no dedicated test — this is an absence-of-pattern guarantee, verified by grep, not runtime assertion.
**Notes:** unchanged since M9 Phase 0 audit.

### NFR-SEC-03 — ORM-only database access
**Status:** ✅ MET
**Implementation:** zero uses of `.raw()`, `cursor()`, or `.extra()` anywhere in the codebase (confirmed via grep).
**Test evidence:** none needed — absence-of-pattern guarantee.
**Notes:** unchanged since M9 Phase 0 audit.

### NFR-SEC-04 — Password hashing
**Status:** ✅ MET (upgraded from ⚠️ PARTIAL)
**Implementation:** `PASSWORD_HASHERS` in `jobportal/settings/base.py:90-97` — `Argon2PasswordHasher` first, `PBKDF2PasswordHasher`/`PBKDF2SHA1PasswordHasher`/`BCryptSHA256PasswordHasher` retained as fallbacks. `argon2-cffi==25.1.0` in `requirements.txt`.
**Test evidence:** verified directly in a shell (M9 Phase 5a) — `make_password()` produces an `argon2$argon2id$...` hash; a simulated pre-M9 PBKDF2 hash still authenticates successfully and is automatically upgraded to Argon2 on that login, verified using Phase 3's isolated-test-DB infrastructure.
**Notes:** before M9, PBKDF2 was active but `argon2-cffi` wasn't installed, so the NFR's own stated "Argon2 upgrade path" didn't functionally exist.

### NFR-SEC-05 — RBAC at the view level
**Status:** ✅ MET
**Implementation:** `RoleRequiredMixin` family (`accounts/permissions.py`) — `JobSeekerRequiredMixin`/`EmployerRequiredMixin`/`AdminRequiredMixin`, applied consistently across every role-gated view since M7.
**Test evidence:** the Rule 9 5-state permission matrix (anonymous/seeker/employer/admin/superuser-without-role) — 30+ verified paths in M8b alone, extended in M9 Phase 5b-ii with the same discipline applied to the 3 new file-download views (`accounts/tests/test_download_views.py`, `companies/tests/test_views.py::CompanyLogoViewTests`).
**Notes:** unchanged in substance since M7; M9 extended the pattern to new views rather than introducing anything new.

### NFR-SEC-06 — Upload validation (MIME/extension/size)
**Status:** ✅ MET (upgraded from ❌ GAP)
**Implementation:** `accounts/validators.py` — `_get_file_mime_type()` (line 8) content-sniffs via `python-magic`; `validate_image_size()` (line 25) and `validate_resume_file()` (line 38) both check size, then extension (resume only), then real MIME content, additively (Rule 8) on top of the pre-existing size/extension checks.
**Test evidence:** `accounts/tests/test_validators.py` — 13 tests covering valid PDF/JPEG/PNG/GIF/WebP, a renamed executable with a spoofed extension and content-type for both the resume and image paths, a disallowed-but-real image format (TIFF), and empty files. 100% coverage on `accounts/validators.py`.
**Notes:** before M9, `validate_image_size` checked size only (no extension or content check at all); `validate_resume_file` checked size + `.pdf` extension but never verified actual file content — a renamed malicious file passed both validators. `python-magic==0.4.27` added to `requirements.txt`; the system dependency `libmagic1` documented in `README.md` (already present on this dev machine and most Linux distributions by default).

### NFR-SEC-07 — Sensitive files behind controlled views
**Status:** ✅ MET (upgraded from ❌ GAP)
**Implementation:** `accounts/views.py::ResumeDownloadView` (line 315) and `::ProfilePhotoView` (line 370); `companies/views.py::CompanyLogoView` (line 55). `jobportal/urls.py`'s dev-only `static()` media-serving block removed entirely — dev now matches production security posture. All 6 template references to direct file URLs (`applications/templates/applications/application_detail.html` and `applicant_detail.html`, `dashboard/templates/dashboard/employer_dashboard.html`, `accounts/templates/accounts/profile.html` ×2, `companies/templates/companies/company_detail.html`) replaced with the new `{% url %}` patterns.
**Test evidence:** `accounts/tests/test_download_views.py` (14 tests) + `companies/tests/test_views.py::CompanyLogoViewTests` (3 tests) — owner/admin/employer-with-a-real-application access; non-owner, wrong-employer, and anonymous access all correctly denied (404, not 403, per Rule 9 — prevents resume-PK enumeration); missing-file-on-disk and nonexistent-object cases; a real, direct GET to a resume's actual `/media/` path confirmed 404 in a live shell check.
**Notes:** before M9, resumes (containing real PII — name, address, phone, education, work history), profile photos, and company logos were all served directly via `MEDIA_URL`/`MEDIA_ROOT` with zero authorization check — anyone who knew or guessed a file's URL could fetch it. Resumes are the most sensitive of the three and get the strictest access control (owner/admin/employer-with-a-real-application-from-that-resume only); logos remain intentionally public (they already appear on public job listings, matching `CompanyDetailView`'s own unauthenticated access); photos sit in between (any authenticated user, matching the existing "profiles are visible when relevant" product intent — though no current template actually shows one user's photo to another, so this path is provisioned ahead of an actual consumer, not exercised by one today).

### NFR-SEC-08 — Session expiry
**Status:** ✅ MET
**Implementation:** `SESSION_COOKIE_AGE` (2 hours default, `jobportal/settings/base.py`), `SESSION_EXPIRE_AT_BROWSER_CLOSE = False` overridden per-login when "Remember Me" is unchecked (`accounts/views.py::CustomLoginView.form_valid()`).
**Test evidence:** `accounts/tests/test_views.py::CustomLoginViewRememberMeTests` (added M9 Phase 4, using `get_expire_at_browser_close()` — the correct Django session API, after an initial test draft used the wrong one and was corrected per Rule 4 discipline).
**Notes:** unchanged since M9 Phase 0 audit; the only M9 touch was closing a coverage gap on this existing, already-correct behavior.

### NFR-SEC-09 — Rate limiting on login
**Status:** ✅ MET (upgraded from ❌ GAP)
**Implementation:** `django-axes==8.3.1` — `AUTHENTICATION_BACKENDS` (`jobportal/settings/base.py:57`), `AxesMiddleware` (last in `MIDDLEWARE`, per django-axes' own documented requirement), `AXES_FAILURE_LIMIT = 5`, `AXES_COOLOFF_TIME = 1` (hour), `AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]` (both dimensions tracked and locked out independently — prevents both classic brute-force against one account and credential-stuffing rotation across usernames from one IP).
**Test evidence:** `accounts/tests/test_axes.py` — 9 tests, 100% coverage on the test file, verifying: below-threshold failures don't lock out; the threshold-triggering failure returns 429 (verified empirically — `AxesMiddleware`'s own docstring incorrectly claims 403); a locked-out user is blocked even with the correct password; a successful login before threshold resets the counter (`AXES_RESET_ON_SUCCESS`); both lockout-scope directions (IP survives username rotation, username survives IP rotation); admin-initiated reset via `axes.utils.reset()`; and that `AccessAttempt` is visible in Django admin.
**Notes:** before M9, nothing was implemented — no `django-axes`, no `django-ratelimit`, no custom throttling anywhere; the login endpoint accepted unlimited attempts. Rate limiting is disabled specifically during automated test runs (`jobportal/settings/dev.py`, `if "test" in sys.argv: AXES_ENABLED = False`) so ordinary tests reusing usernames/IPs across many test methods don't trip unrelated lockouts — real local `runserver` use keeps rate limiting active, since `dev.py` serves both purposes.

### NFR-SEC-10 — Audit trail for admin actions
**Status:** ✅ MET
**Implementation:** M8a's `AuditLog` infrastructure (`core/models.py`, `core/services.py::write_audit_log`), wired into every M7 moderation action.
**Test evidence:** extensive M8a coverage, unchanged in M9 beyond the `accounts/services.py` → package refactor (M9 Phase 2), which preserved every function's behavior byte-for-byte (verified: 0 test changes required, 0 test failures).
**Notes:** unchanged since M8a; M9 touched the containing file's structure, not its behavior.

### NFR-SEC-11 — Secrets from environment variables
**Status:** ✅ MET (upgraded from ⚠️ MOSTLY MET)
**Implementation:** `SECRET_KEY = env("SECRET_KEY")` (`jobportal/settings/base.py:18`) — no fallback default; `django-environ`'s `env()` raises `ImproperlyConfigured` when the variable is genuinely absent from both the environment and `.env`.
**Test evidence:** verified directly (M9 Phase 5a) — temporarily renamed `.env` aside, ran `env -u SECRET_KEY python manage.py check`, confirmed the exact failure: `django.core.exceptions.ImproperlyConfigured: Set the SECRET_KEY environment variable`. Restored `.env` immediately; confirmed `manage.py check` clean again.
**Notes:** before M9, a missing `SECRET_KEY` silently fell back to the hardcoded string `"django-insecure-change-me-in-.env"` — functional, but a live security hole if ever deployed with a missing `.env`. All other secrets (DB credentials, email credentials) were already `env()`-sourced without fallback defaults; only `SECRET_KEY` had the insecure convenience default.

### NFR-SEC-12 — HTTPS/HSTS/secure cookies/DEBUG off in production
**Status:** ✅ MET
**Implementation:** `jobportal/settings/prod.py` — `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS` (30 days) with subdomains + preload, `SECURE_CONTENT_TYPE_NOSNIFF`, `DEBUG = False`.
**Test evidence:** none — this configuration only takes effect when `DJANGO_SETTINGS_MODULE=jobportal.settings.prod`, which the test suite never uses (tests run under `jobportal.settings.dev`). Verified by direct code inspection only.
**Notes:** unchanged since before M9. This is the one "MET" item in this document whose status rests on reading the settings file rather than an executed test — flagged explicitly here rather than silently presented with the same confidence as the other 11. A genuine production/staging deployment (M10 scope) would be the first point this configuration is actually exercised end-to-end.

## 3. Remediation ADRs (M9 Phase 5 decisions)

### ADR: Argon2 as primary hasher, PBKDF2 retained as fallback (SEC-04)
- **Context:** Django's default `PASSWORD_HASHERS` list starts with PBKDF2; Argon2 (the current OWASP-recommended default) requires the `argon2-cffi` package, which wasn't installed.
- **Options considered:** (1) leave PBKDF2 as-is, accept the gap between docs/03's stated "Argon2 upgrade path" and reality; (2) add Argon2 as the primary hasher, keep PBKDF2 (and BCrypt) as fallback verifiers for existing hashes.
- **Choice:** (2).
- **Rationale:** Django's password-hashing framework is designed for exactly this transition — the first hasher in the list is used for all new hashes, while every listed hasher can still *verify* an existing hash of its own format, and a successful login using a non-primary hasher automatically re-hashes the password to the primary one. This gives every existing user a transparent upgrade path with no forced password reset.
- **Consequence / trade-off:** none of note — verified directly that a simulated pre-M9 PBKDF2 user authenticates successfully and is silently upgraded to Argon2 on that same login.

### ADR: python-magic content sniffing as additive validation (SEC-06)
- **Context:** existing validators checked file size and (for resumes only) extension — neither is a reliable signal against a deliberately-renamed malicious upload.
- **Options considered:** (1) extension-only checks (status quo, insufficient); (2) content-type sniffing via `python-magic` (wraps the system `libmagic` library); (3) a third-party validation service/API.
- **Choice:** (2).
- **Rationale:** `python-magic` is a lightweight, well-established wrapper around a library already present on the target Linux deployment; it requires no network call, no third-party service dependency, and integrates as one additional check inside the existing validator functions (Rule 8: additive, not replacing the existing size/extension checks).
- **Consequence / trade-off:** adds one new system-level dependency (`libmagic1`) — documented in `README.md`; already present on most Linux distributions including this dev machine, so no friction observed in practice.

### ADR: authenticated file-download views, extending M9's scope (SEC-07)
- **Context:** resumes/photos/logos were served via direct `MEDIA_URL` access with no authorization; a proper fix requires new views and URLs, which nominally conflicts with M9's stated "no new views" cleanup-milestone framing.
- **Options considered:** (1) extend M9's scope for this one narrow remediation; (2) defer entirely to M10; (3) document as an accepted, permanent gap.
- **Choice:** (1) — resolved explicitly by the user at Phase 0's close ("milestone scope is a claim subject to audit findings, not a fixed constraint," codified as a Rule 15 refinement).
- **Rationale:** resumes carry real PII; an unauthenticated, enumerable download path is a live, meaningful vulnerability, not a stylistic gap — deferring a real data-exposure issue to a later milestone for the sake of preserving a scope label would be the wrong trade-off.
- **Consequence / trade-off:** 3 new views, 3 new URLs, and 6 template edits — a larger single-phase footprint than any other M9 sub-phase, but narrowly scoped to exactly the file-serving concern and nothing else.

### ADR: django-axes with independent username+IP tracking (SEC-09)
- **Context:** no rate limiting existed anywhere; three approaches were available for adding it.
- **Options considered:** (1) `django-axes` (login-specific, minimal view-level code, DB-backed by default); (2) `django-ratelimit` (more general-purpose, per-view decorators, better suited to API rate limiting than auth); (3) a custom middleware reimplementing the same tracking/lockout logic.
- **Choice:** (1).
- **Rationale:** Rule 8 — don't invent what a well-maintained, purpose-built package already provides. `django-axes` plugs into `AUTHENTICATION_BACKENDS` transparently, requiring zero changes to the actual login view. `AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]` tracks both dimensions independently (not as a combined tuple), so lockout fires when *either* the account or the source IP crosses the threshold — this specifically defeats an attacker who tries to bypass a per-account limit by rotating usernames from one IP, or bypass a per-IP limit by distributing attempts across many IPs against one account.
- **Consequence / trade-off:** a new DB-backed dependency (10 migrations) and a small, fixed per-login-attempt query overhead; rate limiting must be disabled for the general automated test suite (via a `sys.argv` check in `dev.py`) to avoid unrelated tests tripping lockouts — axes-specific behavior is tested separately with it explicitly re-enabled.

### ADR: SECRET_KEY hard-fail over insecure fallback (SEC-11)
- **Context:** `SECRET_KEY` had a hardcoded insecure fallback string, active only if `.env` was missing or didn't set it.
- **Options considered:** (1) keep the convenience fallback (status quo); (2) remove it, letting Django/`django-environ` raise `ImproperlyConfigured` at startup if genuinely unset.
- **Choice:** (2).
- **Rationale:** every other secret in this project (DB credentials, email credentials) already fails loudly if unset; `SECRET_KEY`'s fallback was the one inconsistent exception, and it's arguably the single most security-critical setting in a Django project (it underpins session signing, CSRF tokens, and password-reset tokens). A silent insecure default defeats the entire purpose of externalizing secrets to `.env` in the first place.
- **Consequence / trade-off:** none observed — `.env` in this repository already had a real `SECRET_KEY` value before this change, so no workflow was disrupted; verified directly that removing and restoring `.env` produces exactly the intended fail-loud/recover-cleanly behavior.

## 4. Deferred Security Items

- **SEC-12's production posture is unverified by test** (see Section 2) — a genuine staging/production deployment is the natural point this gets its first live verification. Tracked as M10 scope in `docs/deferred_work.md`.
- **X-Sendfile / X-Accel-Redirect for file serving** — `FileResponse` (Django reading and streaming the file itself) was chosen for M9 over a web-server-offloaded serving mechanism; sufficient for FYP-scale traffic, revisit only if a real performance concern materializes (Rule 8: don't build infrastructure ahead of demonstrated need).
- **Async email delivery** — unrelated to this review's NFR-SEC scope directly, but flagged in `docs/deferred_work.md` since email delivery timing can matter for some auth flows (e.g., verification link delivery latency under load).
- **Shared color-token approach** — purely cosmetic, not a security item; included in `docs/deferred_work.md` for completeness only.

## 5. Ongoing Discipline

M9's security remediation work repeatedly demonstrated the value of this project's cumulative rule
discipline (see `docs/rules_catalog.md` for full text):

- **Rule 4 refinement (Phase 5b-iii):** when a test assertion fails against actual behavior, the
  correct response is to investigate which one is wrong — not to adjust the assertion until it
  passes. A first-draft axes test asserted the wrong lockout-scope outcome; investigating (rather
  than loosening the assertion) revealed the *assertion* was wrong, and the real, intended
  security behavior (IP-based lockout survives username rotation) was confirmed and preserved.
- **Rule 15 catches accumulated in every one of Phase 5's five sub-phases:** `requirements.txt`'s
  exact-pinning convention overriding sketch-suggested version ranges (5a); Django's `CharField`
  `strip=True` default making a custom validator's raise unreachable via normal input (5b-i); the
  `Resume.profile`/`Company.employer_profile` OneToOneField field-name and reverse-accessor errors
  that would have crashed the view on first real use (5b-ii); `django-axes`' actual installed
  version (8.3.1, not the sketch's assumed 6.x) and its middleware docstring's incorrect claim of a
  403 response where the real code returns 429 (5b-iii).
- **Rule 19 (command-truncation discipline)** was applied throughout M9's own coverage-sweep work
  (Phase 4) — verifying full, untruncated `coverage report` output before concluding a gap was
  real or closed, consistent with its own M8b-ii origin.

This document should be revisited whenever a future milestone adds a new NFR-SEC-relevant surface
(a new upload type, a new file-serving path, a new auth-adjacent view) — treat it as living
documentation, not a one-time M9 artifact.
