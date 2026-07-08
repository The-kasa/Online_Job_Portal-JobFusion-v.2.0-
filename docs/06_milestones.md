# Milestone Plan
## Online Job Portal — Phase 1

Durations are expressed in relative weeks assuming a part-time, single-semester pace (default
assumption — rescale freely once your actual deadline is confirmed). Each milestone ends with a
review/approval checkpoint before the next one starts, per the project's development rules.

| # | Milestone | Modules covered | Est. duration | Depends on | Status |
|---|---|---|---|---|---|
| M0 | Phase 1 — Requirement Analysis (this document set) | SRS, FRs, NFRs, user stories, MVP scope | 1 week | — | Done |
| M1 | Phase 2 — Architecture & Database Design | ER diagram, full schema, folder structure, tech decisions | 1–2 weeks | M0 approved | Done |
| M2 | Project Scaffolding + Auth Module | Django project setup, settings split, `accounts` app: register/login/logout/verify/reset, RBAC | 1–2 weeks | M1 | Done |
| M3 | Profile Modules | Job Seeker profile, Employer profile, Company profile | 1–2 weeks | M2 | Done |
| M4 | Job + Search Modules | Job CRUD, categories, job types, keyword/filter search, pagination | 2 weeks | M3 | Done |
| M5 | Application + Resume Modules | Apply flow, status tracking, shortlist/reject, resume upload/validate | 2 weeks | M4 | Next |
| M6 | Dashboards (MVP) | Basic stat dashboards for all three roles | 1 week | M5 | |
| M7 | Admin Module | Approve employer/job, manage categories, suspend users | 1 week | M6 | |
| M8 | Advanced Modules | Notifications, interview scheduling, saved jobs, Chart.js analytics, reporting, activity log/audit trail | 2–3 weeks | M7 | |
| M9 | Security Hardening + Testing | Full NFR-SEC checklist, unit/integration/functional tests, coverage report | 1–2 weeks | M8 | |
| M10 | Documentation + Deployment + Viva Prep | README, developer/user guides, diagrams, deployment guide, viva notes | 1 week | M9 | |

**Indicative total:** ~13–17 weeks at this pace — comfortably fits a ~3-month timeline with buffer, and
compresses naturally if the real deadline is shorter (M8's advanced modules are the first candidate to
trim, consistent with the MVP/Advanced split in [`05_mvp_scope.md`](05_mvp_scope.md)).

## Checkpoint protocol
At the end of each milestone:
1. Summarize what was built and how to test it manually.
2. Confirm it against the relevant FR-xxx / NFR-xxx items.
3. Get explicit go-ahead before starting the next milestone (Development Rule #4).

## Next immediate step
Once this Phase 1 package (docs 01–06) is reviewed and approved, Phase 2 (Architecture & Database
Design — ER diagram, full folder structure, model relationships) begins as its own planned, approved
step — no code is written before that.
