# User Guide

A walkthrough of the platform from each role's perspective. Every flow described here was verified
against the actual application behavior during development (not written from an idealized design),
so following these steps on a real running instance should match exactly.

## Job Seeker Walkthrough

1. **Register.** Go to `/accounts/register/`, choose "Job Seeker," and submit a username, email, and
   password. Your account is created but inactive until you verify your email.
2. **Verify your email.** In development, the verification link prints to the console instead of
   being emailed — copy it from the terminal running `manage.py runserver`. In production, check
   your real inbox. Clicking the link activates your account and logs you in.
3. **Build your profile.** From "My Profile," add your bio, address, date of birth, and a photo, then
   add education entries, work experience, and certificates one at a time via their own "Add" links.
   Each entry that lists an end date requires either an end date or checking "currently
   studying"/"currently working" — the form rejects submitting neither.
4. **Upload a resume.** Under the Resume section, upload a PDF (only PDFs are accepted — both by
   file extension and by real content verification, so a renamed non-PDF file is rejected even if
   you rename its extension). Uploading a new resume automatically marks it active and your previous
   one inactive; only your active resume is used when you apply to a job.
5. **Search for jobs.** From "Browse Jobs," filter by keyword, category, location, job type,
   experience level, or remote-only, and sort by newest, deadline, or salary.
6. **Save a job for later.** Click "Save" on any job in the list or its detail page — it appears
   under "Saved Jobs" on your dashboard, with a live count. Saving doesn't apply to the job; the two
   are independent.
7. **Apply to a job.** From a job's detail page, click "Apply" and optionally add a cover letter.
   Your active resume is attached automatically — there's no separate resume picker at apply time.
8. **Track your applications.** "My Applications" lists every job you've applied to with its current
   status (submitted, under review, shortlisted, rejected, or hired). Your dashboard also shows a
   status-distribution chart once you have at least one application.
9. **Check notifications.** The navbar shows an unread count when you have new notifications (e.g.,
   an employer schedules an interview). Clicking a notification with a related link takes you there
   and marks it read in the same step.

## Employer Walkthrough

1. **Register.** Go to `/accounts/register/`, choose "Employer," verify your email the same way as a
   job seeker.
2. **Wait for admin approval.** A new employer account cannot post jobs until an admin approves it —
   attempting to create a job before approval redirects you to your account home with an explanation
   message, not an error page.
3. **Set up your company profile.** Once approved, go to "Manage Company" and fill in your company
   name, industry, size, description, and logo. You have exactly one company profile — this same page
   handles both creating it the first time and editing it afterward.
4. **Post a job.** From "Post a Job," fill in the title, category, description, job type, experience
   level, location, and application deadline. New jobs start as a **draft** — they aren't visible to
   job seekers yet.
5. **Submit for admin review.** From "My Jobs," submit a draft job for review. An admin must approve
   it before it becomes publicly visible; if rejected, you'll see the admin's stated reason and can
   edit and resubmit.
6. **Review applicants.** Once your job is published and receiving applications, "My Jobs" shows an
   "Applicants (N)" count per job — click through to see each applicant's profile summary and
   download their resume.
7. **Shortlist or reject.** From an applicant's detail page, change their status using the dropdown —
   only the transitions that make sense from their current status are offered (e.g., you can't jump
   straight from "submitted" to "hired").
8. **Schedule an interview.** Once an applicant is shortlisted, a "Schedule Interview" option appears
   — set a future date/time, mode (on-site/remote/phone), and location or meeting link.
9. **Archive old postings.** A published or pending job can be archived once you're done with it;
   archiving a draft directly isn't allowed — submit it or leave it as a draft instead.

## Admin Walkthrough

1. **Log in** with a superuser account created via `python manage.py createsuperuser`, or any account
   with the admin role.
2. **Approve employers.** "Pending Employers" lists every employer awaiting approval — approve or
   reject each with a reason (rejection deletes the account, freeing the email/username for a fresh
   registration attempt).
3. **Approve jobs.** "Pending Jobs" works the same way for job postings submitted for review.
4. **Manage users.** The user list lets you suspend an account (with a required reason) or reactivate
   a previously suspended one. A suspended user cannot log in until reactivated.
5. **View a user's activity.** From any user's detail page, "Activity Log" shows their login history,
   registration, profile updates, and application submissions — each with a timestamp and, where
   available, the originating IP address.
6. **Review the audit trail.** The platform-wide audit log records every moderation action (who
   approved/rejected what, and when) — filter it by admin, action type, or date range.
7. **Manage categories.** Create, edit, or delete job categories used throughout the platform's
   search filters and job-posting form.
8. **Generate reports.** From the dashboard's "Reports" section, choose user growth, job postings, or
   application volume — each renders as a table over a date range (defaulting to the last 30 days)
   with a "Download CSV" link for the same data.

## Notes for All Roles

- **Notifications** are shared infrastructure across all three roles — the bell/count in the navbar
  behaves identically whoever you're logged in as.
- **Session timeout:** you're logged out automatically after 2 hours of inactivity unless you check
  "Remember Me" at login, which extends the session instead of expiring it at browser close.
- **Repeated failed logins** lock your account out temporarily after 5 attempts (from either the
  same username or the same network) — wait an hour, or ask an admin to clear the lockout from the
  Django admin panel's "Access Attempts" section.

Screenshots would strengthen this guide further but weren't captured during M10 — every flow above
is verified against actual application behavior and works with text-only narration; adding
screenshots is a reasonable low-effort addition if time allows before the viva.
