# Software Requirements Specification (SRS)
## Online Job Portal

**Degree:** Bachelor of Computer Science (Hons.) — Network Technology and Cybersecurity
**Document status:** Phase 1 — Draft for approval
**Framework:** Python Django | **Database:** SQLite (dev) / PostgreSQL (production-ready)
**Frontend:** HTML5, CSS3, Bootstrap 5, JavaScript, AJAX, Chart.js

---

## 1. Introduction

### 1.1 Purpose
This document specifies the functional and non-functional requirements for the **Online Job Portal**, a
web application connecting job seekers, employers, and administrators. It is the baseline against which
all later design, implementation, and testing work is validated, and the primary reference document for
the final year project viva.

### 1.2 Scope
The system allows:
- **Job seekers** to register, build a profile (skills, education, experience, certificates, resume),
  search/filter jobs, apply, and track applications.
- **Employers** to register, verify their company, post and manage jobs, and manage applicants through
  to interview scheduling.
- **Administrators** to approve employers/jobs, manage users, and monitor the platform via dashboards,
  reports, and audit logs.

Out of scope for this project: payment processing, real-time chat, third-party job board integrations,
native mobile apps.

### 1.3 Intended Audience
- Project developer (student)
- Academic supervisor / examiners (viva)
- Future maintainers (portfolio/open-source readers)

### 1.4 Definitions and Acronyms
| Term | Meaning |
|---|---|
| SRS | Software Requirements Specification |
| MVP | Minimum Viable Product |
| FR | Functional Requirement |
| NFR | Non-Functional Requirement |
| CRUD | Create, Read, Update, Delete |
| RBAC | Role-Based Access Control |
| ATS-like | Applicant-tracking-style workflow (shortlist/reject/interview) |

---

## 2. Overall Description

### 2.1 Product Perspective
A standalone, three-tier Django web application (see companion architecture doc in Phase 2). It is not
an extension of an existing system. SQLite is used for development; the data layer is designed to be
portable to PostgreSQL without model changes (Django ORM abstracts the engine).

### 2.2 User Classes and Characteristics
| User class | Description | Technical proficiency |
|---|---|---|
| Guest | Unauthenticated visitor | Any |
| Job Seeker | Registered candidate seeking employment | Low–medium |
| Employer | Registered recruiter/company representative | Low–medium |
| Admin | Platform operator/moderator | Medium–high |

### 2.3 Operating Environment
- Server: any OS running Python 3.x + Django (dev: local machine; prod-ready: Linux + Gunicorn + Nginx)
- Client: modern desktop/mobile browsers (Chrome, Firefox, Edge, Safari), responsive via Bootstrap 5
- Database: SQLite file (dev), PostgreSQL (prod-ready)

### 2.4 Design and Implementation Constraints
- Must use Django's built-in authentication system as the base (extended, not replaced)
- Must follow PEP-8 and Django project-layout conventions
- File uploads (resumes, logos, photos) constrained by size/type validation
- Single-region deployment assumption (no multi-region data replication)

### 2.5 Assumptions and Dependencies
- Email delivery relies on an SMTP provider (console backend acceptable for dev/viva)
- Users have access to a modern browser with JavaScript enabled for AJAX search/autocomplete
- No dedicated DevOps budget — deployment guide targets a single VPS or PaaS instance

---

## 3. Stakeholders
| Stakeholder | Interest |
|---|---|
| Student/developer | Deliver a working, well-documented, gradeable project |
| Academic supervisor/examiners | Assess architecture, code quality, completeness, security, viva defense |
| Admin (platform operator) | Keep the platform clean, moderated, and healthy |
| Employer | Hire candidates efficiently |
| Job seeker | Find and apply to relevant jobs efficiently |
| Guest | Evaluate the platform before registering |

---

## 4. External Interface Requirements

### 4.1 User Interfaces
- Public pages: landing page, job listing/search, job detail, login/register, contact, FAQ
- Job seeker area: dashboard, profile editor, resume manager, saved jobs, application tracker
- Employer area: dashboard, company profile, job CRUD, applicant management, interview scheduling
- Admin area: dashboard, user/employer/job moderation, reports, analytics, logs, settings
- Shared: custom 404/500 pages, toast notifications, validation messages, loading spinners

### 4.2 Hardware Interfaces
None (standard web server/client hardware only).

### 4.3 Software Interfaces
- Django ORM ↔ SQLite/PostgreSQL
- SMTP service for transactional email (verification, password reset, notifications)
- Browser ↔ Django via HTTP/HTTPS, AJAX (fetch/XHR) for search and dynamic UI
- Chart.js consuming JSON endpoints for dashboard analytics

### 4.4 Communications Interfaces
HTTPS in production; CSRF-protected form submissions; email over SMTP (TLS).

---

## 5. System Features (High-Level)

Each feature below is elaborated into numbered functional requirements in
[`02_functional_requirements.md`](02_functional_requirements.md).

| # | Feature | Priority |
|---|---|---|
| 1 | Authentication & RBAC (register, login, email verification, password reset) | Must |
| 2 | Job Seeker Profile (skills, education, experience, certificates, resume) | Must |
| 3 | Employer & Company Profile | Must |
| 4 | Job Management (create/update/publish/archive, job types, deadlines) | Must |
| 5 | Job Search & Filtering (keyword, category, location, salary, AJAX) | Must |
| 6 | Application Module (apply, track, shortlist, reject) | Must |
| 7 | Resume Module (upload/preview/download/replace, validation) | Must |
| 8 | Interview Scheduling | Should |
| 9 | Notifications (email + in-app) | Should |
| 10 | Dashboards (Job Seeker / Employer / Admin, Chart.js) | Must (basic) / Should (charts) |
| 11 | Admin Moderation (approve employers/jobs, suspend users) | Must |
| 12 | Reporting & Analytics | Should |
| 13 | Settings Module | Could |
| 14 | Feedback / Contact / FAQ Modules | Could |
| 15 | Activity Log & Audit Trail | Should |
| 16 | Saved Jobs | Should |

See [`05_mvp_scope.md`](05_mvp_scope.md) for the full MVP-vs-advanced breakdown and
[`04_user_stories.md`](04_user_stories.md) for user-story-level detail.

---

## 6. Document Map
- [`02_functional_requirements.md`](02_functional_requirements.md) — FR-xxx catalogue by module
- [`03_non_functional_requirements.md`](03_non_functional_requirements.md) — security, performance, etc.
- [`04_user_stories.md`](04_user_stories.md) — role-based user stories mapped to FR ids
- [`05_mvp_scope.md`](05_mvp_scope.md) — MVP vs advanced/Phase-2 feature split
- [`06_milestones.md`](06_milestones.md) — milestone plan mapped to modules
- [`07_architecture.md`](07_architecture.md) — three-tier architecture, folder structure (Phase 2)
- [`08_database_design.md`](08_database_design.md) — ER diagram, models, constraints (Phase 2)

## 7. Approval
This SRS requires sign-off (informal, via user confirmation) before Phase 2 (Architecture & Database
Design) begins, per project development rules.
