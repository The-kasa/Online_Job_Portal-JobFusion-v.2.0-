# Non-Functional Requirements
## Online Job Portal — Phase 1

## 1. Security (NFR-SEC)

| ID | Requirement |
|---|---|
| NFR-SEC-01 | All forms protected against CSRF using Django's CSRF middleware/tokens |
| NFR-SEC-02 | All templates auto-escape output to prevent XSS; any raw HTML rendering is explicitly reviewed |
| NFR-SEC-03 | All database access goes through the Django ORM (parameterized queries) — no raw SQL string interpolation |
| NFR-SEC-04 | Passwords hashed using Django's configured hasher (PBKDF2 default, Argon2 upgrade path) |
| NFR-SEC-05 | Role-based permissions enforced at the view/permission-class level, not just hidden in templates |
| NFR-SEC-06 | Uploaded files (resumes, logos, photos) validated for MIME type, extension, and max size before storage |
| NFR-SEC-07 | Uploaded files stored outside of directly executable paths; served via controlled views where sensitive |
| NFR-SEC-08 | Sessions expire after a configurable idle period; "Remember Me" extends but does not remove expiry |
| NFR-SEC-09 | Login attempts are rate-limited/throttled to reduce brute-force risk |
| NFR-SEC-10 | Sensitive admin actions are recorded in an audit trail (see FR-075/076) |
| NFR-SEC-11 | Secrets (SECRET_KEY, DB credentials, email credentials) loaded from environment variables (`.env`), never committed |
| NFR-SEC-12 | Production settings enforce HTTPS, secure cookies, HSTS, and disable `DEBUG` |

## 2. Performance
| ID | Requirement |
|---|---|
| NFR-PERF-01 | Standard page responses render within 500ms under local/dev load |
| NFR-PERF-02 | List views (jobs, applicants) are paginated (default 20 items/page) to bound query cost |
| NFR-PERF-03 | Frequently filtered fields (job category, location, status, dates) are indexed at the DB level |
| NFR-PERF-04 | AJAX search returns results without a full page reload, targeting sub-second response on typical dev data volumes |

## 3. Scalability
| ID | Requirement |
|---|---|
| NFR-SCAL-01 | Data layer uses Django ORM exclusively so the same codebase runs on SQLite (dev) and PostgreSQL (prod) without model changes |
| NFR-SCAL-02 | Static/media file handling is configurable to point at a CDN/object storage in production without code changes |
| NFR-SCAL-03 | Application is stateless at the process level (sessions in DB/cache) so it can run behind a load balancer with multiple workers |

## 4. Usability
| ID | Requirement |
|---|---|
| NFR-USE-01 | UI is responsive (Bootstrap 5 grid) and usable on mobile, tablet, and desktop breakpoints |
| NFR-USE-02 | Form validation errors are shown inline, next to the relevant field, in plain language |
| NFR-USE-03 | Destructive actions (delete job, suspend user) require a confirmation step |
| NFR-USE-04 | Consistent navigation: role-appropriate navbar/sidebar on every authenticated page |

## 5. Reliability & Availability
| ID | Requirement |
|---|---|
| NFR-REL-01 | Unhandled errors show a custom 500 page, not a raw stack trace, in production |
| NFR-REL-02 | Missing pages show a custom 404 page with navigation back to the site |
| NFR-REL-03 | Critical operations (application submission, job publish) are wrapped in DB transactions to avoid partial writes |

## 6. Maintainability
| ID | Requirement |
|---|---|
| NFR-MAINT-01 | Code follows PEP-8; enforced via linting during development |
| NFR-MAINT-02 | Each Django app is self-contained (models/views/forms/services/tests) per the agreed folder structure |
| NFR-MAINT-03 | Business logic that isn't pure request/response handling lives in `services.py`, not in views |
| NFR-MAINT-04 | Test suite covers models, forms, views, and permissions per app |

## 7. Portability
| ID | Requirement |
|---|---|
| NFR-PORT-01 | Project runs from a documented `requirements.txt` inside a virtual environment |
| NFR-PORT-02 | Environment-specific config (DB, email, debug flags) isolated via `.env` + `django-environ`-style settings split |

## 8. Legal / Data Handling
| ID | Requirement |
|---|---|
| NFR-LEGAL-01 | Resumes and personal profile data (PII) are only accessible to the owning user, relevant employer, and admin |
| NFR-LEGAL-02 | Users can delete their account, which removes or anonymizes their PII per a documented retention rule |
| NFR-LEGAL-03 | Contact/feedback form data is not shared with third parties |

---
Cross-reference: security items above are elaborated further in the Phase-2 architecture doc's security
design section, and validated in the Phase-9 testing/security-review milestone
(see [`06_milestones.md`](06_milestones.md)).
