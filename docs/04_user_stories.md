# User Stories
## Online Job Portal — Phase 1

Format: *As a [role], I want to [action], so that [benefit].*
Each story references the FR-xxx it implements (see [`02_functional_requirements.md`](02_functional_requirements.md)).

## Guest
| Story | FR |
|---|---|
| As a guest, I want to browse open job listings without registering, so that I can evaluate the platform before committing | FR-043–045 |
| As a guest, I want to search and filter jobs by keyword/location/category, so that I find relevant roles quickly | FR-043, FR-044 |
| As a guest, I want to view a company's public profile and its open jobs, so that I can research the employer | FR-023 |
| As a guest, I want to register as a job seeker or employer, so that I can access role-specific features | FR-001 |
| As a guest, I want to browse FAQs and submit a contact message, so that I can get help before registering | FR-065, FR-067 |

## Job Seeker
| Story | Priority | FR |
|---|---|---|
| As a job seeker, I want to verify my email after registering, so that I can activate my account | Must | FR-002 |
| As a job seeker, I want to build a profile with skills, education, and experience, so that employers see my qualifications | Must | FR-011–014 |
| As a job seeker, I want to upload my resume as a PDF, so that I can apply to jobs with one click | Must | FR-036 |
| As a job seeker, I want to apply to a job with a single click using my saved profile/resume, so that applying is fast | Must | FR-030 |
| As a job seeker, I want to track the status of my applications, so that I know where I stand | Must | FR-032 |
| As a job seeker, I want to save jobs for later, so that I don't lose track of interesting postings | Should | FR-077, FR-078 |
| As a job seeker, I want to see my profile-completion percentage, so that I know what to improve | Should | FR-017 |
| As a job seeker, I want to receive a notification when my application status changes, so that I stay informed | Should | FR-041 |
| As a job seeker, I want to see recommended jobs on my dashboard, so that I discover relevant openings | Should | FR-049 |
| As a job seeker, I want to reset my password if I forget it, so that I can regain access | Must | FR-006, FR-069, FR-070 |

## Employer
| Story | Priority | FR |
|---|---|---|
| As an employer, I want to register and verify my email, so that I can start using the platform | Must | FR-002, FR-018 |
| As an employer, I want my account approved by an admin before posting jobs, so that the platform stays trustworthy | Must | FR-019 |
| As an employer, I want to create a company profile with a logo, so that my brand is represented | Must | FR-020, FR-021 |
| As an employer, I want to post a job with type, salary range, deadline, and required skills, so that I attract the right candidates | Must | FR-024, FR-027 |
| As an employer, I want to update, archive, or feature a job posting, so that I can manage its lifecycle | Must/Should | FR-025, FR-026 |
| As an employer, I want to view and filter applicants for my job, so that I can screen candidates efficiently | Must | FR-033 |
| As an employer, I want to shortlist or reject a candidate, so that I can progress my hiring pipeline | Must | FR-034 |
| As an employer, I want to schedule an interview with a shortlisted candidate, so that I can move to the next hiring stage | Should | FR-035 |
| As an employer, I want a dashboard showing my job and application stats, so that I can gauge hiring performance | Must | FR-048 |

## Admin
| Story | Priority | FR |
|---|---|---|
| As an admin, I want to approve or reject new employer registrations, so that only legitimate companies can post jobs | Must | FR-053 |
| As an admin, I want to approve or reject job postings before they go live, so that content quality is maintained | Must | FR-029, FR-054 |
| As an admin, I want to suspend a user account, so that I can respond to abuse or policy violations | Must | FR-055 |
| As an admin, I want to manage job categories, so that listings stay organized | Must | FR-056 |
| As an admin, I want a platform-wide dashboard with charts, so that I can monitor overall health at a glance | Must/Should | FR-050, FR-051 |
| As an admin, I want to generate reports on growth and activity, so that I can review platform performance over time | Should | FR-058 |
| As an admin, I want to view an audit trail of sensitive actions, so that I can investigate issues after the fact | Should | FR-075, FR-076 |
| As an admin, I want to view a user's activity log, so that I can support moderation decisions | Should | FR-073, FR-074 |

---
Prioritization above (Must/Should/Could) feeds directly into [`05_mvp_scope.md`](05_mvp_scope.md).
