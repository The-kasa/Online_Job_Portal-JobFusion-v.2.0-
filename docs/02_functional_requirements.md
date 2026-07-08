# Functional Requirements
## Online Job Portal — Phase 1

Priority key (MoSCoW): **M**ust have · **S**hould have · **C**ould have · **W**on't have (this phase)

Each requirement: ID, description, actor(s), priority, acceptance criteria.

---

## 1. Authentication Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-001 | User can register as Job Seeker or Employer with email, password, role selection | Guest | M |
| FR-002 | System sends an email verification link on registration; account inactive until verified | System | M |
| FR-003 | User can log in with email/username + password | All | M |
| FR-004 | User can enable "Remember Me" to extend session lifetime | All | S |
| FR-005 | User can log out, invalidating the session | All | M |
| FR-006 | User can request a password reset via email link | All | M |
| FR-007 | Passwords are hashed (Django default PBKDF2/Argon2) and never stored/logged in plaintext | System | M |
| FR-008 | System enforces role-based access control on all views (RBAC) | System | M |
| FR-009 | System locks/flags an account after repeated failed login attempts | System | S |
| FR-010 | Sessions expire after a configurable idle timeout | System | S |

**Acceptance criteria (sample, FR-002):** Given a new registration, an email with a signed, expiring
verification link is sent; the account cannot log in until the link is visited; expired/used links show
a clear error and allow resending.

## 2. Profile Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-011 | Job seeker can create/edit profile: photo, bio, contact info | Job Seeker | M |
| FR-012 | Job seeker can add/edit/remove skills | Job Seeker | M |
| FR-013 | Job seeker can add/edit/remove education entries | Job Seeker | M |
| FR-014 | Job seeker can add/edit/remove experience entries | Job Seeker | M |
| FR-015 | Job seeker can add/edit/remove certificates | Job Seeker | S |
| FR-016 | Job seeker can showcase projects/portfolio links | Job Seeker | C |
| FR-017 | System computes and displays profile-completion percentage | System | S |

## 3. Employer Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-018 | Employer can register and verify email | Employer | M |
| FR-019 | Employer profile requires admin approval before posting jobs | Employer/Admin | M |
| FR-020 | Employer can create/edit company profile linked to their account | Employer | M |

## 4. Company Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-021 | Employer can upload/replace a company logo (validated type/size) | Employer | M |
| FR-022 | Employer can edit company description, website, industry, size | Employer | S |
| FR-023 | Public company profile page lists the company's active jobs | Guest | S |

## 5. Job Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-024 | Employer can create a job posting (title, description, category, type, salary range, experience level, deadline, location, required skills, benefits) | Employer | M |
| FR-025 | Employer can update or delete their own job postings | Employer | M |
| FR-026 | Employer can publish, archive, or mark a job as featured | Employer | M/S (featured=S) |
| FR-027 | Job supports types: Internship, Full-Time, Part-Time, Contract, Remote, Hybrid, On-site | Employer | M |
| FR-028 | Job automatically closes/hides after its application deadline | System | S |
| FR-029 | Admin can approve or reject a submitted job before it goes public | Admin | M |

## 6. Application Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-030 | Job seeker can apply to an open job with one click (using profile + resume) | Job Seeker | M |
| FR-031 | System prevents duplicate applications to the same job by the same user | System | M |
| FR-032 | Job seeker can track application status (Submitted/Under Review/Shortlisted/Rejected/Hired) | Job Seeker | M |
| FR-033 | Employer can view, filter, and sort applicants for their jobs | Employer | M |
| FR-034 | Employer can shortlist or reject a candidate, triggering a status-change notification | Employer | M |
| FR-035 | Employer can schedule an interview (date/time/location or link) for a shortlisted candidate | Employer | S |

## 7. Resume Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-036 | Job seeker can upload a resume as PDF | Job Seeker | M |
| FR-037 | System validates file type (PDF only) and max file size | System | M |
| FR-038 | Job seeker can preview their uploaded resume in-browser | Job Seeker | S |
| FR-039 | Job seeker can download or replace their resume | Job Seeker | M |
| FR-040 | Employer can download an applicant's resume | Employer | M |

## 8. Notification Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-041 | System sends email notifications for: welcome, verification, password reset, application status change, interview scheduled, employer approval/rejection | System | S |
| FR-042 | System shows in-app notifications with a read/unread indicator | All | S |

## 9. Search Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-043 | Guest/Job Seeker can search jobs by keyword | Guest | M |
| FR-044 | Search supports filters: category, company, location, salary range, experience, job type, remote | Guest | M |
| FR-045 | Search results support sorting (relevance, date, salary) and pagination | Guest | M |
| FR-046 | Search updates results via AJAX without full page reload | Guest | S |
| FR-047 | Search box offers keyword autocomplete suggestions | Guest | C |

## 10. Dashboard Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-048 | Employer dashboard shows total/active/closed jobs and applications, with recent applicants | Employer | M |
| FR-049 | Job seeker dashboard shows profile completion, applied/saved jobs, interviews, recommended jobs | Job Seeker | M |
| FR-050 | Admin dashboard shows platform-wide counts (users, jobs, applications, companies) | Admin | M |
| FR-051 | Dashboards render charts (Chart.js) for trends over time | All (role dashboards) | S |

## 11. Admin Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-052 | Admin can view/manage all users (job seekers, employers) | Admin | M |
| FR-053 | Admin can approve/reject employer registrations | Admin | M |
| FR-054 | Admin can approve/reject/suspend job postings | Admin | M |
| FR-055 | Admin can suspend or reactivate user accounts | Admin | M |
| FR-056 | Admin can manage job categories | Admin | M |
| FR-057 | Admin can configure system-wide settings | Admin | C |

## 12. Reporting Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-058 | Admin can generate reports on user growth, job postings, and application volume over a date range | Admin | S |
| FR-059 | Reports can be exported (CSV at minimum) | Admin | C |

## 13. Analytics Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-060 | System aggregates metrics (jobs per category, applications per job, time-to-hire) for dashboard charts | System | S |

## 14. Settings Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-061 | User can update account settings (email, password, notification preferences) | All | S |
| FR-062 | Admin can configure global settings (site name, email backend, file size limits) | Admin | C |

## 15. Feedback Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-063 | User can submit feedback/rating about the platform | All | C |
| FR-064 | Admin can view submitted feedback | Admin | C |

## 16. Contact Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-065 | Guest can submit a contact message (name, email, message) | Guest | C |
| FR-066 | Admin can view and mark contact messages as resolved | Admin | C |

## 17. FAQ Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-067 | Guest can browse frequently asked questions | Guest | C |
| FR-068 | Admin can manage (add/edit/remove) FAQ entries | Admin | C |

## 18. Password Reset Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-069 | User requests reset link via email; link is single-use and time-limited | All | M |
| FR-070 | User sets a new password meeting complexity rules via the reset link | All | M |

## 19. Email Verification Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-071 | New accounts require email verification before full access | System | M |
| FR-072 | User can request the verification email be resent | All | S |

## 20. Activity Log Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-073 | System logs key user actions (login, job posted, application submitted) with timestamp | System | S |
| FR-074 | Admin can view a user's activity log | Admin | S |

## 21. Audit Trail Module
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-075 | System records before/after state for sensitive admin actions (approvals, suspensions, deletions) | System | S |
| FR-076 | Admin can view the audit trail with filtering by actor/date/action type | Admin | S |

## 22. Saved Jobs
| ID | Requirement | Actor | Priority |
|---|---|---|---|
| FR-077 | Job seeker can save/unsave a job for later | Job Seeker | S |
| FR-078 | Job seeker can view a list of saved jobs from their dashboard | Job Seeker | S |

---

**Traceability:** every module named in the master project brief appears above. See
[`04_user_stories.md`](04_user_stories.md) for these requirements expressed as user stories, and
[`05_mvp_scope.md`](05_mvp_scope.md) for how Must/Should/Could priorities map to MVP vs later phases.
