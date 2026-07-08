# Viva Notes

One consolidated document for viva preparation — synthesizes every milestone's own demo script
(`docs/milestones/*.md`) and the project's architecture/security/testing story into a single,
rehearsable narrative.

## 1. Elevator Pitch (2 minutes)

This is JobFusion, an online job portal connecting three roles — job seekers, employers, and platform admins —
built with Django following an iterative-waterfall SDLC across 10 milestones. A job seeker builds a
profile, browses and filters jobs, saves and applies to them, and tracks status through to hire. An
employer posts jobs (gated on admin approval), reviews applicants, shortlists, and schedules
interviews. An admin moderates the whole platform — approving employers and jobs, managing
categories, suspending accounts, and reviewing a full audit trail — plus generates activity reports
with CSV export. Every dashboard shows live Chart.js visualizations. The project closes with a
dedicated security-hardening milestone (M9): Argon2 password hashing, real upload content
validation, authenticated file downloads, login rate limiting, and a fully documented NFR-SEC
posture. 614 tests, 99% coverage, 19 codified project rules refined across every milestone.

## 2. Architecture Overview

One Django app per bounded concern — `core` (shared models), `accounts` (users/profiles/auth/file
downloads), `companies`, `jobs`, `applications`, `notifications`, `dashboard` (cross-app views only,
no models of its own). Every app follows the same shape: thin views → fat `services.py` (business
logic, transactions) → models. Full ER diagram: `docs/08_database_design.md`. Full rationale for the
app split: `docs/07_architecture.md`.

Settings are split `base.py`/`dev.py`/`prod.py` — SQLite + console email in dev, PostgreSQL + SMTP +
full HTTPS/HSTS enforcement in prod, selected via `DJANGO_SETTINGS_MODULE`.

## 3. Feature Demonstration Script (15-20 min, rehearsable)

Consolidated from every milestone's own demo table (`docs/milestones/M5_completion_summary.md`
onward) into one coherent click-through:

1. Register as a job seeker, verify email (link prints to console in dev), log in.
2. Build a profile: bio, photo, education, experience, a resume upload — show the PDF-only
   validation reject a non-PDF file, and show it reject a *renamed* non-PDF (SEC-06: real content
   sniffing, not just the `.pdf` extension).
3. Browse jobs, apply filters (category/location/type/remote), save one job, apply to another with
   a cover letter.
4. Show the seeker dashboard: saved-jobs count, application status distribution chart.
5. Log out, register as an employer, show the "must be approved" block when attempting to post a
   job before approval.
6. Log in as admin, approve the employer, approve their subsequently-submitted job posting.
7. Log back in as the employer: set up a company profile with a logo, view the applicant from step
   3, shortlist them, schedule an interview.
8. Log in as the seeker again: show the notification for the interview, the updated application
   status.
9. Back to admin: show the audit trail entry for the approval actions, the user activity log for
   the seeker, and generate a user-growth report with CSV download.
10. Show a resume download attempt from an unauthorized second seeker account → 404, not 403
    (SEC-07 + Rule 9 discipline — no signal that the resume exists at all).
11. Demonstrate login rate limiting: 4 failed logins → generic error, 5th → HTTP 429, then show an
    admin clearing the lockout from Django admin's "Access Attempts."
12. Run `python manage.py test accounts.tests.test_axes -v 2` live — the suite proves the
    rate-limiting guarantee under direct observation, not just a claim.

## 4. Key Technical Decisions

Pulled from the milestone ADRs most likely to draw questions — full detail in each milestone's own
completion summary (`docs/milestones/`) and `docs/security_review.md` §3 for all 5 security ADRs.

- **`docs/08`'s schema wins over prompt sketches** (M8a) — a richer `GenericForeignKey`-based design
  was considered for the audit log and rejected in favor of the simpler, already-decided
  `model_name`/`object_id` pair; no other generic relation exists anywhere else in the codebase.
- **Signal-based vs. service-based notification wiring** (M8a) — suspend/reactivate notifications
  fire from a signal (catches every future code path that flips the suspension flag), not the
  service function itself, avoiding a second, competing integration point.
- **`SavedJob` is semantically distinct from `Application`** (M8b-i) — a seeker can save a job
  without applying, or apply without saving; kept as two separate models rather than merged.
- **Chart data delivered via inline `json_script`, not a new API endpoint** (M8b-ii) — every
  dashboard already computes and passes a stats dict to its template; chart data is just more keys
  in that dict, avoiding a second round-trip and a second authorization surface.
- **Argon2 primary, PBKDF2 retained as fallback** (M9, SEC-04) — Django's hasher list transparently
  upgrades existing users on their next successful login; no forced password resets.
- **Authenticated file-download views over direct `MEDIA_URL` access** (M9, SEC-07) — resumes carry
  real PII; this was judged a live vulnerability worth extending M9's "no new views" cleanup-scope
  restriction for, not deferring to preserve a scope label.
- **`django-axes` with independent username+IP lockout tracking** (M9, SEC-09) — deliberately
  defeats both a classic single-account brute-force *and* a credential-stuffing attacker rotating
  usernames from one IP.

## 5. Testing + Quality Story

- **614 tests, 99% coverage** (only `jobportal/asgi.py`/`wsgi.py` — deployment entrypoints never
  exercised by design — remain below 100%).
- **19 codified project rules** (`docs/rules_catalog.md`), refined continuously since M5 — covering
  template conventions, query-count discipline, factory-uniqueness discipline, and (the most-refined
  rule in the catalog) verification discipline: don't trust a plausible-sounding claim — about a
  framework, a package version, a prior milestone's own summary, or a test's own first-draft
  assertion — without checking it against the actual source or behavior.
- **An isolated smoke-test database helper** (`scripts/smoke_test_db.py`, M9) and **test-time
  isolation for both rate limiting and file storage** (`jobportal/settings/dev.py`, M9) — ad-hoc
  exploration and the automated suite both run against throwaway resources, not real dev state.

## 6. Security Story

12-item NFR-SEC checklist (`docs/security_review.md`) — 11 of 12 fully met after M9, one
(SEC-12, HTTPS/HSTS enforcement) verified by code inspection rather than a live deployment, honestly
flagged as such rather than presented with false confidence. Five real gaps closed in M9 with
empirical verification at every step: Argon2 password hashing, real upload content-type sniffing
(not just extension checks), authenticated file-download views replacing raw `MEDIA_URL` access,
login rate limiting, and a `SECRET_KEY` that fails startup loudly instead of silently falling back
to an insecure default.

## 7. Anticipated Questions + Prepared Answers

**"Why Django and not FastAPI/Flask?"**
Django's batteries-included approach (ORM, auth, admin, forms, migrations) matched a solo-developer,
single-semester timeline better than assembling the equivalent from smaller libraries — the admin
site alone eliminated an entire category of internal-tooling work, and the ORM's migration system
handled 9 milestones of incremental schema change without any manual SQL.

**"How do you prevent SQL injection?"**
Every database access goes through the Django ORM — confirmed via a repo-wide grep for `.raw()`,
`cursor()`, and `.extra()`, all absent (NFR-SEC-03, `docs/security_review.md`). Parameterization is
the ORM's default behavior, not something added defensively.

**"How do you handle password security?"**
Argon2 (OWASP's current recommendation) as the primary hasher, with PBKDF2/BCrypt retained to verify
existing hashes without forcing a reset (SEC-04). Passwords are never logged, never stored in
`AuditLog`/`ActivityLog` before/after states, and Django's own password validators (similarity,
minimum length, common-password, numeric-only rejection) run on every registration.

**"What happens when many users register at once?" (scale honesty)**
Query-count bounds are tested (`assertNumQueries`) on every list/dashboard view to catch N+1 patterns
before they reach production scale, and login itself is now rate-limited (SEC-09). That said, this
project hasn't been load-tested at real production traffic — SQLite in development and a single
PostgreSQL instance in the documented production path would need connection pooling and likely a
read replica well before "many users at once" became a bottleneck. Honest answer: correctness and
security were prioritized over load-testing within the project's timeline; `docs/deferred_work.md`
notes async email delivery and X-Sendfile file-serving as the first two things worth revisiting if
traffic scale became a real concern.

**"How would you deploy this in production?"**
Three documented paths (`docs/deployment_guide.md`): Docker Compose (recommended — a 3-service
stack, `Dockerfile`/`docker-compose.yml`/`deploy/nginx.conf` all in the repo), a traditional VPS
(systemd + nginx + certbot), or a PaaS platform (Railway/Render/Fly.io, which would need object
storage added for media files given their ephemeral filesystems). None were exercised against a
live server for this project — deployment was scoped as "Could have, documented regardless" per
`docs/05_mvp_scope.md`'s own MoSCoW decision, and that's stated plainly in the guide rather than
implied to be more tested than it is.

**"What would you do differently?"**
Set up the isolated test-database and test-media-storage infrastructure (both eventually built in
M9) from the very first milestone that touched file uploads or ad-hoc smoke testing, rather than
discovering the dev-database/dev-media pollution problem only once M9's own audit went looking for
it. Both fixes were small once identified, but 336 accumulated test files and months of ad-hoc
manual cleanup discipline (Rule 17) were the cost of not building the seam earlier.

**"How do you know your tests actually verify security?"**
Every security remediation in M9 was verified empirically before its test was written — not assumed
from a package's documentation. Two concrete examples: `django-axes`'s own middleware docstring
claims a lockout returns HTTP 403; triggering a real lockout in a shell showed it's actually 429,
and the test suite asserts the real, observed value, not the documented one. And a first-draft test
for the rate limiter's lockout scope initially asserted the *wrong* outcome (expected no lockout
across a username rotation); investigating why it failed — rather than loosening the assertion to
make it pass — revealed the failure was correct, security-relevant behavior, and the test was
rewritten to actually verify the guarantee instead of accidentally weakening it.

## 8. Live Demo Backup Plan

If the live demo environment fails during the viva: `docs/milestones/*.md` (M5 through M9) each
contain a "Demo Script for Viva" table that was written and refined at the actual moment each
feature was verified working — reading through 2-3 of these tables narratively, alongside the
architecture/security documents already cited above, covers the same ground without a live
environment. No screenshots or recorded video were captured during M10; if time allows before the
actual viva, a short screen recording of the Section 3 walkthrough above would be the highest-value
addition to this fallback plan.

## 9. What's Not Built and Why

Full detail and rationale table: `docs/deferred_work.md`. Briefly: payment processing, real-time
chat, native mobile apps, ML-based resume screening, third-party job-board integrations, video
interviews, and multi-language content were never in scope for any milestone — not cut for time, but
never part of the project's own SRS/FR set (`docs/01_SRS.md`, `docs/02_functional_requirements.md`)
to begin with. Items that *were* in scope but deferred past M9 for time/priority reasons: async
email delivery, HTML email templates, chart interactivity, advanced report export formats (PDF/Excel),
and a live (not just code-inspected) verification of production HTTPS enforcement.
