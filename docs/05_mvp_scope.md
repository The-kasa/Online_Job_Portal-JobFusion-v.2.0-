# MVP Scope vs Advanced Features
## Online Job Portal — Phase 1

Purpose: give the implementation phases a concrete, ordered target. "MVP" is what must exist for a
working, demoable, gradeable core; "Advanced" is what elevates the project from working to
enterprise-grade/portfolio-grade. This split drives the milestone order in
[`06_milestones.md`](06_milestones.md) and will be re-confirmed with the user before Phase 2 begins.

## MVP (Must-have core)

| Module | Included in MVP |
|---|---|
| Authentication | Register, login, logout, email verification, password reset, RBAC |
| Job Seeker Profile | Basic profile, skills, education, experience, resume upload |
| Employer Profile | Registration, admin approval |
| Company | Company profile + logo |
| Job | Create/update/delete/publish, job types, salary, deadline, required skills |
| Search | Keyword + category/location/type filter, pagination |
| Application | Apply, prevent duplicates, status tracking, employer view/filter, shortlist/reject |
| Resume | Upload (PDF), validate, download/replace |
| Dashboard | Basic (non-chart) stats for Job Seeker, Employer, Admin |
| Admin | Approve employer/job, manage categories, suspend user |
| Security | CSRF, XSS, SQLi protection, password hashing, session handling (all NFR-SEC baseline items) |

This is the set that must be fully working and tested before considering the project "functionally
complete" for a viva demo.

## Advanced / Phase-2 (Should/Could — build after MVP is solid)

| Module | Feature | Priority |
|---|---|---|
| Application | Interview scheduling | Should |
| Notification | Email + in-app notifications | Should |
| Dashboard | Chart.js visual analytics on all three dashboards | Should |
| Reporting | Report generation, CSV export | Should/Could |
| Analytics | Aggregated metrics (time-to-hire, per-category stats) | Should |
| Activity Log / Audit Trail | Action logging, audit views | Should |
| Saved Jobs | Save/unsave, saved-jobs list | Should |
| Search | AJAX live search, autocomplete | Should/Could |
| Settings | User + admin configurable settings | Could |
| Feedback / Contact / FAQ | Public-facing support modules | Could |
| UI polish | Dark mode, animations, richer icon set | Could |
| Deployment | PostgreSQL + Gunicorn + Nginx + Docker production stack | Could (documented regardless; live deployment optional per earlier decision) |

## Rationale for ordering
1. Nothing else matters if auth/RBAC is insecure or broken — it gates every other module.
2. Job posting and application are the platform's core value loop; search makes that loop usable.
3. Resume handling is required for applications to be meaningful, so it rides alongside Application.
4. Dashboards start as simple stat displays (MVP) and only get charts once there's real data flowing
   through the MVP modules to visualize.
5. Notifications, reporting, analytics, and audit trail are valuable but not blocking — they enrich an
   already-functional platform, which matches typical final-year-project grading rubrics (working core
   demo first, polish/extras second).

## Open decision for the user
Confirm this MVP boundary before Phase 2 architecture work begins — in particular whether **Interview
Scheduling** and **Notifications** should be pulled into MVP (they're commonly expected in a job-portal
demo) or kept in Advanced as scoped here.
