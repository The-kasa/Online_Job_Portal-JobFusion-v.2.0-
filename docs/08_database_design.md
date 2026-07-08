# Database Design
## Online Job Portal — Phase 2

## 1. Entity Relationship Diagram

```mermaid
erDiagram
    USER ||--o| JOBSEEKERPROFILE : "has (role=job_seeker)"
    USER ||--o| EMPLOYERPROFILE : "has (role=employer)"
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ ACTIVITYLOG : performs
    USER ||--o{ AUDITLOG : "acts as actor"
    USER ||--o| FEEDBACK : submits

    EMPLOYERPROFILE ||--|| COMPANY : owns
    COMPANY ||--o{ JOB : posts

    JOBCATEGORY ||--o{ JOB : categorizes
    JOB }o--o{ SKILL : requires
    JOBSEEKERPROFILE }o--o{ SKILL : has

    JOBSEEKERPROFILE ||--o{ EDUCATION : lists
    JOBSEEKERPROFILE ||--o{ EXPERIENCE : lists
    JOBSEEKERPROFILE ||--o{ CERTIFICATE : lists
    JOBSEEKERPROFILE ||--o{ RESUME : uploads
    JOBSEEKERPROFILE ||--o{ SAVEDJOB : saves
    JOB ||--o{ SAVEDJOB : "saved by"

    JOB ||--o{ APPLICATION : receives
    JOBSEEKERPROFILE ||--o{ APPLICATION : submits
    RESUME ||--o{ APPLICATION : "snapshot used in"
    APPLICATION ||--o{ INTERVIEW : "scheduled for"
```

*(Renders as a diagram in any Mermaid-aware markdown viewer, e.g. GitHub, VS Code preview.)*

---

## 2. Models

### `accounts` app

**User** (extends `AbstractUser`)
| Field | Type | Notes |
|---|---|---|
| role | CharField, choices | `admin` / `employer` / `job_seeker` |
| is_verified | BooleanField | set True after email verification |
| phone | CharField | optional |
| created_at | DateTimeField | auto_now_add |

**JobSeekerProfile** — OneToOne → User
| Field | Type | Notes |
|---|---|---|
| user | OneToOneField(User, on_delete=CASCADE) | |
| photo | ImageField | validated size/type |
| bio | TextField | |
| address | CharField | |
| date_of_birth | DateField | nullable |
| skills | ManyToManyField(Skill, blank=True) | |
| profile_completion | PositiveSmallIntegerField | computed/cached % |

**EmployerProfile** — OneToOne → User
| Field | Type | Notes |
|---|---|---|
| user | OneToOneField(User, on_delete=CASCADE) | |
| position | CharField | job title at the company |
| is_approved | BooleanField | admin gate before posting jobs |
| approved_at | DateTimeField | nullable |
| approved_by | ForeignKey(User, null=True, on_delete=SET_NULL) | which admin approved |

**Education** — FK → JobSeekerProfile (on_delete=CASCADE)
`institution, degree, field_of_study, start_date, end_date (nullable), currently_studying (bool)`

**Experience** — FK → JobSeekerProfile (on_delete=CASCADE)
`company_name, job_title, start_date, end_date (nullable), currently_working (bool), description`

**Certificate** — FK → JobSeekerProfile (on_delete=CASCADE)
`title, issuer, issue_date, credential_url (optional), file (optional)`

**Resume** — FK → JobSeekerProfile (on_delete=CASCADE)
`file (FileField, PDF only, size-validated), uploaded_at, is_active (bool — exactly one active per profile, enforced in service layer)`

### `companies` app

**Company** — OneToOne → EmployerProfile (on_delete=CASCADE)
`name, slug (unique), logo, description, website, industry, size (choices), address, created_at`

### `core` app

**Skill**
`name (unique), slug`

**ActivityLog** — FK → User (on_delete=CASCADE)
`action (CharField), description, ip_address, created_at`

**AuditLog** — FK → User as `actor` (on_delete=SET_NULL, null=True — keep the log even if the actor account is later deleted)
`action_type (choices: create/update/delete/approve/reject/suspend/reactivate), model_name, object_id, before_state (JSONField), after_state (JSONField), created_at`

> **Note:** `reactivate` was added in M8a Phase 1 as an additive `action_type` to preserve FR-076's filter granularity for user reactivation events. Forcing `reactivate_user` into `update` would lose the ability to filter for "show me all reactivations" — a semantic distinction Rule 12 requires.

**ContactMessage**
`name, email, subject, message, is_resolved (bool), created_at`

**Feedback** — FK → User (nullable, on_delete=SET_NULL — allow anonymous feedback)
`rating (1-5, validated), comment, created_at`

### `jobs` app

**JobCategory**
`name (unique), slug (unique), description`

**Job** — FK → Company (CASCADE), FK → JobCategory (PROTECT — don't allow deleting a category with live jobs)
| Field | Type | Notes |
|---|---|---|
| title, slug (unique) | | |
| description | TextField | |
| job_type | CharField, choices | Internship/Full-Time/Part-Time/Contract/Remote/Hybrid/On-site |
| salary_min, salary_max | DecimalField | nullable (some postings omit salary) |
| experience_level | CharField, choices | entry/mid/senior/lead |
| location | CharField | |
| is_remote | BooleanField | |
| required_skills | ManyToManyField(Skill, blank=True) | |
| benefits | TextField | |
| deadline | DateField | validated: must be in the future on creation |
| status | CharField, choices | draft/pending_approval/published/rejected/archived |
| is_featured | BooleanField | |
| approved_by | ForeignKey(User, null=True, on_delete=SET_NULL) | |
| views_count | PositiveIntegerField, default=0 | |
| created_at, updated_at | DateTimeField | |

**SavedJob** — FK → JobSeekerProfile (CASCADE), FK → Job (CASCADE)
`saved_at`; **unique_together (job_seeker, job)**

### `applications` app

**Application** — FK → Job (CASCADE), FK → JobSeekerProfile (CASCADE), FK → Resume (PROTECT — keep the
exact resume version that was submitted even if the seeker uploads a new one)
| Field | Type | Notes |
|---|---|---|
| cover_letter | TextField | optional |
| status | CharField, choices | submitted/under_review/shortlisted/rejected/hired |
| applied_at, updated_at | DateTimeField | |

**unique_together (job, job_seeker)** — prevents duplicate applications (FR-031).

**Interview** — FK → Application (CASCADE)
`scheduled_at (DateTimeField), mode (choices: onsite/remote), location_or_link, notes, status (choices: scheduled/completed/cancelled), created_at`

### `notifications` app

**Notification** — FK → User (CASCADE)
`notification_type (choices), message, is_read (bool, default False), related_url (optional), created_at`

---

## 3. Relationship Rationale

| Relationship | Type | Why |
|---|---|---|
| User ↔ JobSeekerProfile / EmployerProfile | 1–1 | A user has exactly one role-specific profile; splitting keeps `User` focused on auth and each profile focused on its role's data, rather than one wide table with many nullable columns |
| EmployerProfile ↔ Company | 1–1 | Each employer account manages exactly one company profile in this scope; keeps company data (public-facing) separate from the employer's account data (private) |
| Company → Job | 1–M | One company posts many jobs |
| JobCategory → Job | 1–M | One category groups many jobs; `PROTECT` on delete so an admin can't silently orphan live jobs by deleting a category |
| Job ↔ Skill, JobSeekerProfile ↔ Skill | M–M | A skill is shared across many jobs and many candidates; M2M avoids duplicating skill names as free text and enables "match candidates to jobs by skill" queries |
| JobSeekerProfile → Education/Experience/Certificate/Resume | 1–M | A profile has multiple entries of each over time; `CASCADE` because these have no meaning without the owning profile |
| JobSeekerProfile ↔ Job (via SavedJob) | M–M through explicit model | A join table (rather than a bare M2M field) so `saved_at` can be recorded and `unique_together` enforced |
| Job → Application, JobSeekerProfile → Application | 1–M each | An application is the join between exactly one job and one job seeker; modeled as its own entity (not a bare M2M) because it carries significant state (status, cover letter, timestamps) |
| Resume → Application | 1–M, `on_delete=PROTECT` | Preserves which exact resume version was submitted for a given application, even if the seeker later replaces their resume — protects an audit-relevant historical fact |
| Application → Interview | 1–M | Allows reschedule history (multiple interview rows per application) while the current/latest one drives the UI |
| User → Notification/ActivityLog | 1–M | Each user accumulates many notifications/log entries over time |
| User → AuditLog (actor), `on_delete=SET_NULL` | 1–M | Audit records must outlive the actor's account (e.g., an admin who is later removed) — this is the one FK in the schema deliberately allowed to become "orphaned" by design |

---

## 4. Constraints, Indexes, and Optimization

| Concern | Approach |
|---|---|
| Primary keys | Django default auto-incrementing `id` on every model (no need for custom PKs at this scale) |
| Foreign keys | Explicit `on_delete` chosen per relationship (see table above) — never left to default accidentally |
| Unique constraints | `Company.slug`, `JobCategory.slug`, `Job.slug`, `Skill.name`; `unique_together` on `(job, job_seeker)` for both `Application` and `SavedJob` |
| Indexes | `db_index=True` (or `Meta.indexes`) on `Job.status`, `Job.job_type`, `Job.location`, `Job.category`, `Application.status`, `Notification.is_read` — these are the columns filtered/sorted on most (search, dashboards) |
| Validation rules | File validators (`validators.py`) for resume (PDF, max size) and logo/photo (image type, max size); deadline-in-future validator on `Job`; rating 1–5 validator on `Feedback` |
| Cascade strategy | `CASCADE` for strictly-owned child data (profile → education/experience); `PROTECT` where deleting the parent would silently invalidate meaningful history (category → job, resume → application); `SET_NULL` where the child record must outlive the parent reference (audit log actor) |
| Database optimization | `select_related`/`prefetch_related` used in list views (job list with company+category, application list with job seeker+job) to avoid N+1 queries; pagination (`NFR-PERF-02`) bounds result set size; counters like `Job.views_count` updated via `F()` expressions to avoid race conditions |

---

## 5. SQLite → PostgreSQL Portability

All of the above uses only Django ORM field types and options that exist identically on both backends
(no SQLite-only or Postgres-only column types). The one thing that changes between environments is the
`DATABASES` setting in `jobportal/settings/dev.py` vs `prod.py` — no model or migration changes required
(NFR-SCAL-01).

---

Next: with Phase 1 (SRS) and Phase 2 (Architecture + DB Design) both in place, Phase 3 is project
scaffolding — creating the actual Django project/apps matching this structure — followed by Module 1
(Auth) implementation, per the milestone plan in [`06_milestones.md`](06_milestones.md).
