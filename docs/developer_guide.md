# Developer Guide

Onboarding for anyone new to this codebase. This document covers setup and orientation; it links
out to `docs/rules_catalog.md`, `docs/security_review.md`, and `docs/testing.md` rather than
duplicating their content.

## 1. Getting Started

```bash
python3 -m venv .venv
source .venv/bin/activate
sudo apt install libmagic1        # system dependency for python-magic (SEC-06)
pip install -r requirements-dev.txt
cp .env.example .env              # dev defaults work out of the box, no editing required
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`. Verification/password-reset emails print to the console in
development — copy the activation/reset link from the terminal rather than checking a real inbox.

Run the full test suite:

```bash
python manage.py test
```

614 tests should pass. If any fail on a fresh clone, that's a real problem worth investigating
before writing any new code — see `docs/testing.md` for how this project's tests are structured.

## 2. Project Layout

One Django app per bounded concern, following `docs/07_architecture.md`'s own rationale for the
split:

| App | Owns |
|---|---|
| `core` | Cross-cutting models with no natural single owner: `Skill` (shared by seekers and jobs), `ActivityLog`, `AuditLog` |
| `accounts` | `User` (custom, role-carrying), `JobSeekerProfile`/`EmployerProfile` and their child models (education, experience, certificates, resumes), auth views, file-download views (SEC-07) |
| `companies` | `Company` (one per employer), company profile management, logo download view |
| `jobs` | `Job`, `JobCategory`, `SavedJob`, public job search, employer job-posting CRUD |
| `applications` | `Application`, `Interview`, apply/status-change/interview-scheduling flows |
| `notifications` | In-app + email notification delivery |
| `dashboard` | Per-role dashboards, admin moderation views, reports (no models of its own — reads models owned by other apps) |
| `scripts` | `smoke_test_db.py` — the isolated-database helper, not a Django app |

Every app follows the same internal shape: thin views → fat `services.py` (business logic,
transactions, cross-cutting side effects like notifications/audit logging) → models. `accounts` is
the one app where `services.py` is a package (`accounts/services/{auth,profile,moderation}.py`) —
split by concern during M9, with `__init__.py` re-exporting everything so `from accounts.services
import X` still works exactly as before the split.

## 3. Settings Organization

`jobportal/settings/` is split into `base.py` (everything shared across environments),
`dev.py` (SQLite, console email backend, `DEBUG=True`, and two test-run-only overrides gated on
`if "test" in sys.argv:` — rate limiting disabled and `MEDIA_ROOT` redirected to a temp directory,
both to keep the automated test suite from having side effects on real dev state), and `prod.py`
(PostgreSQL via `DATABASE_URL`, SMTP email, full HTTPS/HSTS enforcement, `SECURE_PROXY_SSL_HEADER`
for reverse-proxy deployments — see `docs/deployment_guide.md`).

`DJANGO_SETTINGS_MODULE` selects which one loads; `manage.py`/`wsgi.py`/`asgi.py` all default to
`jobportal.settings.dev` unless overridden.

## 4. Running the Test Suite

```bash
python manage.py test              # full suite, ~90-120s depending on system load
python manage.py test accounts     # one app only
coverage run manage.py test && coverage report   # coverage, currently 99%
flake8                             # style, 110-char line length codified in setup.cfg
```

Full conventions (factory patterns, the isolated smoke-test DB helper, Rule 5/6/9/16 testing
discipline) are documented in **`docs/testing.md`** — read that before writing new tests rather than
inferring convention from one example file.

## 5. Rules Catalog

This project follows 19 codified rules, refined across every milestone since M5 — covering
everything from template conventions (Rule 1), query-count discipline (Rule 6), test-writing
discipline (Rule 4), to framework-verification discipline (Rule 15, the most-refined rule in the
catalog). **`docs/rules_catalog.md`** is the single authoritative source — read it before making a
non-trivial change, since several rules exist specifically because an earlier milestone got
something wrong the same way you might otherwise.

## 6. Security Posture

**`docs/security_review.md`** documents the full NFR-SEC-01 through NFR-SEC-12 status, including 5
security remediations completed in M9 with full ADR treatment (Argon2 password hashing, upload
content-type sniffing, authenticated file downloads, login rate limiting, fail-loud `SECRET_KEY`).
Read this before touching authentication, file uploads, or file-serving code — the ADRs explain
*why* the current approach was chosen over alternatives that were considered and rejected.

## 7. Where to Add New Features

- **New model:** goes in the app that owns the concept it represents (see the table in §2). If it's
  genuinely shared across apps with no natural single owner, it belongs in `core` — but this is
  rare; check `docs/08_database_design.md`'s ER diagram for precedent before introducing a new
  cross-cutting model.
- **New business logic:** goes in that app's `services.py` (or `services/` package for `accounts`),
  never directly in a view. Views should stay thin — parse the request, call a service function,
  render/redirect.
- **New tests:** go in `<app>/tests/test_<concern>.py`, matching the existing per-concern split
  (`test_models.py`, `test_views.py`, `test_services.py`, `test_forms.py`, `test_permissions.py`
  where relevant). Follow the file's own existing factory convention (some files use the shared
  `applications/tests/factories.py` helpers, others use a local `make_x()` function — `docs/testing.md`
  and `docs/rules_catalog.md`'s Rule 15 file-level-consistency refinement both cover why both
  patterns coexist deliberately).
- **New role-gated view:** compose `LoginRequiredMixin` + one of `JobSeekerRequiredMixin`/
  `EmployerRequiredMixin`/`AdminRequiredMixin` from `accounts/permissions.py` — don't hand-roll a
  role check; every existing role-gated view already uses this pattern.

## 8. Contribution Workflow

This is a solo final-year project with no external contributors and no CI/PR pipeline configured —
there is no branch-naming or PR-template convention to document. If this project ever gains
additional contributors, `docs/rules_catalog.md`'s existing discipline (verify claims, diagnose
before fixing, honor established seams) is the natural foundation for a contribution guide, rather
than something to invent fresh.
