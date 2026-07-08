# System Architecture
## Online Job Portal — Phase 2

## 1. Three-Tier Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  PRESENTATION LAYER                                          │
│  Django Templates, Bootstrap 5, HTML5/CSS3, JS, AJAX,         │
│  Chart.js                                                     │
│  → renders UI, sends/receives HTTP + AJAX requests             │
└───────────────────────────┬───────────────────────────────────┘
                            │ HTTP(S) / JSON (AJAX)
┌───────────────────────────▼───────────────────────────────────┐
│  APPLICATION LAYER                                            │
│  Django: URL routing, Views (CBVs), Forms, Auth/Permissions,    │
│  Services (business logic), Validators, Signals                │
│  → enforces rules, orchestrates data access, never trusts       │
│    the client                                                    │
└───────────────────────────┬───────────────────────────────────┘
                            │ Django ORM (parameterized queries)
┌───────────────────────────▼───────────────────────────────────┐
│  DATA LAYER                                                    │
│  Models, Migrations, SQLite (dev) / PostgreSQL (prod)           │
│  → persistence, relationships, constraints, transactions         │
└─────────────────────────────────────────────────────────────────┘
```

### Presentation Layer
Responsible only for rendering and client-side interaction — no business rules live here.
- **Django Templates** render server-side HTML using context from views; template inheritance
  (`base.html` → role-specific base → page templates) keeps navbars/sidebars consistent.
- **Bootstrap 5** provides the responsive grid, components (cards, modals, toasts), and dark-mode-ready
  utility classes.
- **JavaScript/AJAX** powers live search, autocomplete, dynamic form sections (e.g., add another
  education entry), and dashboard chart data fetches — always against authenticated, permission-checked
  JSON endpoints, never trusted for validation (server re-validates everything).
- **Chart.js** renders dashboard analytics from JSON the application layer prepares.

### Application Layer
This is where Django lives and where all business rules are enforced.
- **URL routing** (`urls.py` per app + root `jobportal/urls.py`) maps clean, namespaced paths
  (`jobs:list`, `applications:detail`) to views.
- **Views** are Class-Based Views (CBVs) wherever a generic pattern fits (ListView, DetailView,
  CreateView, UpdateView, DeleteView) to minimize boilerplate; function-based views are reserved for
  one-off AJAX endpoints. Views stay thin: they call forms/services, they don't contain business logic.
- **Forms** validate and clean user input before it reaches a model or service.
- **Authentication & Permissions**: Django's auth system extended with a custom `User` model
  (role field: admin/employer/job_seeker) plus custom `permissions.py` per app (e.g.,
  `IsJobOwner`, `IsApprovedEmployer`) enforced via mixins/decorators on every view — never relying on
  templates to hide a button as the only protection.
- **Services** (`services.py`) hold business logic that's more than a single model save — e.g.
  "submit an application" needs to check for duplicates, snapshot the current resume, create the
  Application row, and fire a notification signal. That orchestration lives in a service function, not
  the view, so it's independently testable and reusable (e.g., from a future API).
- **Signals** (`signals.py`) handle side effects that should happen automatically and are easy to forget
  otherwise — e.g., creating a `JobSeekerProfile`/`EmployerProfile` row the moment a `User` is created
  with that role, or writing an `ActivityLog` entry when a job is published.
- **Validators** (`validators.py`) hold reusable field-level validation — resume file type/size,
  phone number format, deadline-must-be-future — shared between forms and model `clean()` methods.

### Data Layer
- **Models** define the schema and relationships (see [`08_database_design.md`](08_database_design.md)).
- **Django ORM** is the only path to the database — no raw SQL — which is what makes the SQLite→PostgreSQL
  move a settings change rather than a rewrite (NFR-SCAL-01).
- **Migrations** version-control schema changes.
- **Transactions**: multi-step writes (e.g., submit application + update job's application count) wrapped
  in `transaction.atomic()` to prevent partial state (NFR-REL-03).

---

## 2. Project Folder Structure

```
jobportal/                          # repo root
├── manage.py
├── requirements.txt
├── requirements-dev.txt            # + pytest, coverage, flake8 for local dev
├── README.md
├── .env.example                    # documents required env vars (never commit real .env)
├── .gitignore
├── docs/                           # this SRS/architecture package + diagrams
├── jobportal/                      # project package (settings, root urls)
│   ├── __init__.py
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py                 # shared settings
│   │   ├── dev.py                  # SQLite, DEBUG=True, console email backend
│   │   └── prod.py                 # PostgreSQL, DEBUG=False, HTTPS/HSTS, real email backend
│   ├── urls.py                     # root URL conf, includes each app's urls.py
│   ├── asgi.py
│   └── wsgi.py
├── accounts/                       # custom User, auth flows, job seeker/employer profiles
├── companies/                      # Company model + employer company management
├── jobs/                           # JobCategory, Job, SavedJob, search
├── applications/                   # Application, Interview
├── notifications/                  # Notification model + delivery (email/in-app)
├── dashboard/                      # role-based dashboards, aggregation views, no own models
├── core/                           # cross-cutting: Skill, ActivityLog, AuditLog, ContactMessage,
│                                    # Feedback, shared base classes, shared template tags
├── templates/                      # project-level templates (base.html, 404.html, 500.html,
│                                    # includes/navbar/sidebar), app templates live in
│                                    # <app>/templates/<app>/ for namespacing
├── static/                         # project-level CSS/JS/images (source; collected to staticfiles/)
├── media/                          # user uploads (resumes, logos, photos) — gitignored
└── tests/                          # cross-app integration/functional tests (per-app unit tests live
                                     # inside each app's tests.py/tests/ package)
```

### Why this app split
- **accounts**: everything about *who* a user is — auth, roles, job seeker/employer profiles,
  education/experience/certificates/resume all hang off `JobSeekerProfile`, so they belong where the
  profile lives.
- **companies**: split out from `accounts` because a company is a distinct public-facing entity (has its
  own profile page, is referenced by `jobs.Job`) — keeping it separate avoids `jobs` importing from a
  bloated `accounts` app just to get `Company`.
- **jobs**: job postings, categories, search, and saved jobs — all job-centric and queried together.
- **applications**: the pipeline between a job seeker and a job (application + interview) — kept
  separate from both `accounts` and `jobs` because it's the join/workflow layer between them and has its
  own status machine and permissions.
- **notifications**: a clear cross-cutting concern (every other app triggers notifications) — isolating
  it means other apps depend on a small, stable interface (`notify(user, type, message)`), not on each
  other.
- **dashboard**: intentionally has **no models** — it only aggregates data that already lives in
  `accounts`/`jobs`/`applications`/`companies` for display. Keeping it model-free prevents duplicate
  sources of truth for stats.
- **core**: shared building blocks used by multiple apps — `Skill` is M2M'd from both `accounts`
  (job seeker skills) and `jobs` (required skills), so it can't live in either without creating a
  circular dependency; `ActivityLog`/`AuditLog`/`ContactMessage`/`Feedback` are similarly cross-cutting.

### Why each per-app file exists
| File | Purpose |
|---|---|
| `models.py` | Schema definitions and relationships for this app's entities |
| `admin.py` | Django admin registrations — gives the project a working back-office for free during development and for the admin's non-UI needs |
| `apps.py` | App config; registers signal handlers in `ready()` |
| `forms.py` | ModelForms/Forms with field-level validation and cleaning |
| `views.py` | Thin CBVs/FBVs: auth/permission checks, call a form or service, return a response |
| `urls.py` | App-namespaced URL patterns, included from the root `jobportal/urls.py` |
| `signals.py` | Automatic side effects on model events (e.g., `post_save` on `User` → create profile) |
| `services.py` | Multi-step business logic that doesn't belong in a view or a model method |
| `validators.py` | Reusable validation functions shared between forms and models |
| `permissions.py` | Custom permission checks/mixins (e.g., `IsJobOwnerMixin`) used by views |
| `utils.py` | Small stateless helper functions specific to this app (e.g., slug generation) |
| `context_processors.py` | Injects app-specific data into every template's context where needed (e.g., unread notification count in the navbar) |
| `tests.py` / `tests/` | Unit tests for this app's models, forms, views, permissions |

This mirrors the folder structure in the original brief exactly, with the rationale for *why* each file
exists rather than just restating that it does.

---

## 3. Key Architectural Decisions

| Decision | Choice | Rationale |
|---|---|---|
| User model | Custom `User` extending `AbstractUser` with a `role` field, in `accounts` | Needed from day one — swapping `AUTH_USER_MODEL` later is painful/unsupported once migrations exist |
| Role storage | Single `role` choice field, not separate group-only permissions | Simpler queries (`user.role == 'employer'`), while Django `Group`/`Permission` still used for finer-grained admin permissions |
| Views | CBVs by default, FBVs for AJAX/one-off endpoints | Matches "use CBVs where appropriate" guidance; avoids forcing awkward generic views onto non-CRUD endpoints |
| Business logic location | `services.py`, not fat models or fat views | Keeps views/tests simple; services are unit-testable without an HTTP request |
| Settings | Split `base/dev/prod` + `.env` via `django-environ` | Clean separation of secrets and per-environment behavior (NFR-PORT-02, NFR-SEC-11/12) |
| Skill model placement | `core` app | Avoids circular dependency between `accounts` and `jobs` |
| Dashboard app | No models, aggregation only | Single source of truth for stats; no duplicated counters to keep in sync |
| File storage | Local `media/` in dev; swappable storage backend for prod | Matches NFR-SCAL-02 without over-engineering for a project of this size |

---

Next: [`08_database_design.md`](08_database_design.md) for the full ER diagram, model fields, and
constraints.
