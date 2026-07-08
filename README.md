# JobFusion

*Fuse your talent with the right opportunity.*

Final Year Project — Bachelor of Computer Science (Hons.), Network Technology and Cybersecurity.

An enterprise-style online job portal built with Django, connecting job seekers, employers, and
platform administrators in one system: seekers build a profile and apply to jobs, employers post and
manage job listings and review applicants, and admins moderate the whole platform — approvals,
suspensions, category management, audit trail, and reporting.

**Status:** Milestone M9 (Security Hardening + Refactoring) complete; M10 (Documentation +
Deployment + Viva Prep) in progress. See [`docs/06_milestones.md`](docs/06_milestones.md) for the
full milestone plan and [`docs/milestones/`](docs/milestones/) for each milestone's own completion
summary.

## Features

**Job seekers** can register and verify their email, build a profile (bio, photo, education,
experience, certificates, an active resume), browse and filter published jobs by keyword, category,
location, type, experience level, and remote status, save jobs for later, apply with a cover letter,
track application status, and receive in-app + email notifications.

**Employers** register and wait for admin approval, set up a company profile with a logo, post and
manage job listings (draft → submit for review → published/rejected/suspended/archived), review
applicants per job, shortlist or reject candidates, and schedule interviews for shortlisted
applicants.

**Admins** approve or reject pending employers and job postings, manage job categories, suspend or
reactivate user accounts (with a recorded reason and full audit trail), view a per-user activity log,
review the platform-wide audit trail, and generate user-growth / job-postings / application-volume
reports over a date range with CSV export.

**Cross-cutting:** every dashboard (seeker, employer, admin) shows live Chart.js visualizations
alongside its stats; the login endpoint is rate-limited against brute-force attempts; uploaded
resumes/images are validated by real file-content sniffing, not just extension; resumes, profile
photos, and company logos are served through authenticated, permission-checked views rather than
raw file URLs.

## Tech Stack

- **Backend:** Django 5.2.15, Python 3.12
- **Database:** SQLite (development), PostgreSQL via `psycopg` (production)
- **Frontend:** Bootstrap 5.3.3, Chart.js 4.4.0 (both via CDN)
- **Security:** `argon2-cffi` (Argon2 password hashing), `python-magic` (upload content-type
  sniffing), `django-axes` (login rate limiting)
- **Config:** `django-environ` (`.env`-based settings, split into `base.py`/`dev.py`/`prod.py`)
- **Testing:** Django's built-in test framework, `coverage`, `flake8`
- **Production serving:** `gunicorn`

## Quick Start (development)

Resume/image upload validation uses `python-magic` for content-type sniffing, which wraps the
system `libmagic` library. On Debian/Ubuntu, install it first if it isn't already present:

```bash
sudo apt install libmagic1
```

(Already present on most Linux distributions by default. Windows developers without `libmagic`
installed should use the `python-magic-bin` package instead of `python-magic` locally — do not add
it to `requirements.txt`, since production targets Linux, where `python-magic` alone is sufficient.)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # edit if needed; dev defaults work out of the box
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Then visit `http://127.0.0.1:8000/`. In development, verification/password-reset emails print to the
console instead of being sent — copy the link from the terminal output.

Run the test suite:

```bash
python manage.py test
```

**614 tests, 99% coverage, flake8-clean** (110-char line length, codified in `setup.cfg`) as of M9.

## Project Layout

- `jobportal/settings/` — `base.py` (shared), `dev.py` (SQLite, console email, test-run isolation
  for rate limiting and media storage), `prod.py` (PostgreSQL, SMTP, HTTPS/HSTS enforcement)
- `accounts/`, `companies/`, `jobs/`, `applications/`, `notifications/`, `dashboard/`, `core/` — Django
  apps, one per module (see [`docs/07_architecture.md`](docs/07_architecture.md) for the rationale)
- `scripts/` — `smoke_test_db.py`, an isolated-database context manager for ad-hoc exploratory
  scripts (see [`docs/testing.md`](docs/testing.md))
- `docs/` — SRS, architecture, database design, and milestone documentation (indexed below)

## Documentation Index

| Document | Covers |
|---|---|
| [`docs/01_SRS.md`](docs/01_SRS.md) | Full Software Requirements Specification |
| [`docs/02_functional_requirements.md`](docs/02_functional_requirements.md) | FR-xxx requirements list |
| [`docs/03_non_functional_requirements.md`](docs/03_non_functional_requirements.md) | NFR-xxx checklist, including the NFR-SEC security items |
| [`docs/04_user_stories.md`](docs/04_user_stories.md) | User stories by role |
| [`docs/05_mvp_scope.md`](docs/05_mvp_scope.md) | MoSCoW scope decisions |
| [`docs/06_milestones.md`](docs/06_milestones.md) | Milestone plan (M0–M10) |
| [`docs/07_architecture.md`](docs/07_architecture.md) | App structure, key architectural decisions |
| [`docs/08_database_design.md`](docs/08_database_design.md) | Full ER diagram and model design |
| [`docs/rules_catalog.md`](docs/rules_catalog.md) | Cumulative project discipline — 19 codified rules, refined across milestones |
| [`docs/security_review.md`](docs/security_review.md) | Full NFR-SEC posture and M9's 5 security remediation ADRs |
| [`docs/deferred_work.md`](docs/deferred_work.md) | Consolidated list of everything explicitly deferred, and why |
| [`docs/testing.md`](docs/testing.md) | Testing conventions, including the isolated smoke-test DB helper |
| [`docs/deployment_guide.md`](docs/deployment_guide.md) | Docker / VPS / PaaS deployment paths *(M10)* |
| [`docs/developer_guide.md`](docs/developer_guide.md) | Onboarding for a new contributor *(M10)* |
| [`docs/user_guide.md`](docs/user_guide.md) | Role-by-role walkthrough for end users *(M10)* |
| [`docs/viva_notes.md`](docs/viva_notes.md) | Consolidated demo script and anticipated questions *(M10)* |
| [`docs/milestones/`](docs/milestones/) | Per-milestone completion summaries (M5 onward) |

## License

Academic final-year project — no license file; not intended for external reuse or distribution.
# Online_Job_Portal-jobfusion-
# Online_Job_Portal-jobfusion-
