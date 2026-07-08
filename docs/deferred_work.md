# Deferred Work

**Consolidated from:** `docs/milestones/M8a_completion_summary.md`, `docs/milestones/M8b_completion_summary.md`,
M9 Phase 0 audit, and M9 Phase 5's `docs/security_review.md`.
**Purpose:** single source of truth for everything explicitly deferred past M9, organized by where it
belongs next — so a future milestone (or a viva question) has one place to check rather than
re-reading every prior milestone's own completion notes.

---

## 1. M10 Deployment-Related

Items that fit naturally into a deployment/documentation-focused milestone:

- **Docker Compose configuration** — optional, primarily for portfolio/demo value (a one-command
  local environment). Not required for the platform to function.
- **Nginx configuration for `MEDIA_URL` restriction** — M9's SEC-07 remediation already removes
  direct `MEDIA_URL` serving at the Django/URLconf level (both dev and prod); a production nginx
  config should additionally ensure `/media/` isn't separately exposed by the web server itself.
- **Production `ALLOWED_HOSTS` configuration** — currently `env.list("ALLOWED_HOSTS", default=[])`
  in `jobportal/settings/prod.py`; needs real values set via `.env` at actual deployment time.
- **Static file serving via nginx (or WhiteNoise)** — `STATIC_ROOT`/`collectstatic` are already
  configured; the actual production serving mechanism is undecided.
- **Systemd service units for Gunicorn** — process supervision for a VPS-style deployment.
- **A deployment guide covering VPS + Docker + PaaS options** — currently no such document exists;
  `README.md` only covers local development setup.
- **SEC-12's live verification** — `jobportal/settings/prod.py`'s HTTPS/HSTS/secure-cookie
  configuration is verified by code inspection only (see `docs/security_review.md` §2); a real
  staging/production deployment is the natural point this gets exercised end-to-end for the first
  time.
- **X-Sendfile / X-Accel-Redirect for file serving** — M9's SEC-07 remediation uses Django's own
  `FileResponse` (Option A, chosen deliberately over a web-server-offloaded serving mechanism);
  revisit only if a real performance concern at production traffic scale materializes.

## 2. Post-Viva Enhancements

Items that would improve the platform but aren't required to demonstrate it for the viva:

- **Async email delivery (Celery + Redis, or similar)** — all email (verification, password reset)
  currently sends synchronously via `send_mail()`. Fine at FYP scale; a real concern only under
  production load.
- **HTML email templates** — all transactional email is currently plain text.
- **Chart interactivity** — drill-down, date-range selectors, real-time updates on the M8b-ii
  Chart.js dashboards. Current charts satisfy FR-051/FR-060's stated scope (visualization, not
  interactivity).
- **Advanced report features** — PDF/Excel export, scheduled reports, report caching, custom
  columns, saved report configurations. M8b-iii's CSV export satisfies FR-059's stated minimum.
- **Chart.js CDN vs. vendoring** — currently loaded from `cdn.jsdelivr.net`; revisit only if an
  offline-first or CDN-independence requirement emerges (none currently stated anywhere in the
  project's own docs).
- **Shared color-token approach** — the M8b-ii donut chart's colors duplicate (rather than share) the
  `STATUS_COLOR` badge-color mapping across the Python/JS boundary. Cosmetic consistency only, low
  priority at the current scale (one chart uses status colors).
- **Further `accounts/services.py` reorganization** — M9 Phase 2 already split this into a
  `accounts/services/` package by concern (auth/profile/moderation); the current 3-file split is
  reasonable as-is, no further reorganization identified as needed.
- **Navbar "Saved Jobs" link** — no "My Applications"-style navbar precedent exists to mirror
  symmetrically; the M8b-i dashboard stat tile already covers discoverability without inventing a
  one-off pattern.
- **Command-truncation discipline (Rule 19) — already formalized**, not actually deferred; listed
  here only to note it's *closed*, not still open (M9 Phase 1 codified it as Rule 19 in
  `docs/rules_catalog.md`, resolving the open question M8b-ii left behind).

## 3. Explicitly Out of Scope

Items that have never been in scope for this project at any milestone, listed here for clarity if
ever asked (e.g., at the viva):

- Payment processing (no paid job postings, no subscription tiers)
- Real-time chat between employers and applicants
- Native mobile apps (iOS/Android)
- ML-based resume screening or candidate ranking
- Third-party job-board integrations (LinkedIn, Indeed, etc.)
- Video interviews / interview-platform integration
- Multi-language support (i18n content translation, as opposed to Django's `USE_I18N` framework
  setting, which is already on)

## 4. Rationale Table

| Item | Category | Rationale for deferral | Estimated effort if pursued |
|---|---|---|---|
| Docker Compose config | M10 | Portfolio value, not functional necessity | Small (1-2 days) |
| Nginx `/media/` restriction | M10 | Complements M9's SEC-07 fix; needs a real web server to configure | Small |
| Production `ALLOWED_HOSTS` | M10 | Needs real deployment target/domain | Trivial |
| Static file serving decision | M10 | Undecided mechanism (nginx vs WhiteNoise) | Small |
| Systemd units for Gunicorn | M10 | Needs a real deployment target | Small |
| Deployment guide | M10 | No deployment has happened yet to document | Medium (depends on chosen path) |
| SEC-12 live verification | M10 | Requires an actual staging/production environment | Small, once deployed |
| X-Sendfile/X-Accel-Redirect | Post-viva | No demonstrated performance need at FYP scale | Medium |
| Async email delivery | Post-viva | Synchronous is fine below production load | Medium (new infra: broker + worker) |
| HTML email templates | Post-viva | Cosmetic, not functional | Small |
| Chart interactivity | Post-viva | Beyond FR-051/FR-060's stated scope | Medium |
| Advanced report features | Post-viva | Beyond FR-059's stated minimum (CSV) | Medium-Large |
| Chart.js CDN vs. vendoring | Post-viva | No offline requirement exists today | Small |
| Shared color-token approach | Post-viva | Cosmetic consistency only | Small |
| Further `accounts/services` split | Post-viva | Current 3-file split already reasonable | N/A — not currently needed |
| Navbar "Saved Jobs" link | Post-viva | No symmetric precedent to follow yet | Trivial |
| Payment processing | Out of scope | Never a stated project requirement | N/A |
| Real-time chat | Out of scope | Never a stated project requirement | N/A |
| Native mobile apps | Out of scope | Never a stated project requirement | N/A |
| ML resume screening | Out of scope | Never a stated project requirement | N/A |
| Third-party job-board integration | Out of scope | Never a stated project requirement | N/A |
| Video interviews | Out of scope | Never a stated project requirement | N/A |
| Multi-language content | Out of scope | Never a stated project requirement | N/A |
