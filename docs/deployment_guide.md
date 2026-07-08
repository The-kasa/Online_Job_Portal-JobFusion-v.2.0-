# Deployment Guide

Three deployment paths, each documented end-to-end. Per `docs/05_mvp_scope.md`'s own MoSCoW
decision, deployment is a "Could have" item — **documented regardless of whether a live deployment
is actually performed.** Steps below are marked **[verified]** where they were actually exercised
during M10, and **[documented, not live-tested]** where they follow standard, well-established
practice but weren't run against a real server/domain/certificate for this project.

All three paths assume `requirements-prod.txt` and `jobportal.settings.prod` (PostgreSQL, SMTP
email, HTTPS/HSTS enforcement — see `docs/security_review.md` §2, NFR-SEC-12).

---

## Path 1: Docker Compose (recommended)

Uses `Dockerfile`, `docker-compose.yml`, `deploy/nginx.conf`, and `deploy/entrypoint.sh` at the
project root — 3 services: `web` (Django + gunicorn), `db` (PostgreSQL), `nginx` (reverse proxy +
static file serving).

### Local run

**[documented, not live-tested — no Docker runtime available in this dev environment; the compose
file and Dockerfile were written and reviewed for correctness but not executed end-to-end]**

```bash
cp .env.example .env
# Edit .env: set SECRET_KEY, POSTGRES_PASSWORD, DATABASE_URL (matching POSTGRES_* above),
# EMAIL_* if you want real email delivery instead of it silently failing.

docker compose up --build
```

`deploy/entrypoint.sh` runs `migrate` and `collectstatic` automatically on every container start
before handing off to gunicorn. Visit `http://localhost/` once all 3 services report healthy
(`docker compose ps`).

Create an admin user:

```bash
docker compose exec web python manage.py createsuperuser
```

### Production adaptation

1. **Real domain + SSL.** Point your domain's DNS at the server, then obtain a certificate (Let's
   Encrypt via `certbot --nginx`, run on the host, not inside the nginx container, since certbot
   needs to write to the host's certificate store that `deploy/nginx.conf` would then need
   volume-mounted in). Update `deploy/nginx.conf`'s `server_name` and add a `listen 443 ssl;`
   block with the certificate paths, plus an HTTP→HTTPS redirect on the existing `listen 80;`
   block. Add the corresponding `443:443` port mapping in `docker-compose.yml` (already noted as a
   placeholder comment there).
2. **`ALLOWED_HOSTS`.** Set to your real domain in `.env` — `prod.py` reads this via
   `env.list("ALLOWED_HOSTS", ...)` with no default, so an empty list means Django rejects every
   request until this is set.
3. **`SECRET_KEY`.** Generate a real one (`python -c "import secrets; print(secrets.token_urlsafe(50))"`)
   — `base.py`'s `SECRET_KEY = env("SECRET_KEY")` has no insecure fallback (SEC-11), so the
   container won't start at all without a real value in `.env`.

### Backup strategy for `postgres_data`

The `postgres_data` named volume is the only place data lives outside of source control. A minimal,
cron-friendly backup:

```bash
docker compose exec db pg_dump -U jobportal jobportal > backup_$(date +%F).sql
```

Restore with `docker compose exec -T db psql -U jobportal jobportal < backup_2026-07-07.sql`. For
anything beyond ad-hoc backups, a scheduled `pg_dump` to off-host storage (S3, another server) is
standard practice — not implemented here, noted in `docs/deferred_work.md`.

---

## Path 2: VPS Traditional (Ubuntu/Debian, no Docker)

**[documented, not live-tested — standard, well-established steps, not exercised against a real
VPS for this project]**

1. **Server setup:**

   ```bash
   sudo apt update && sudo apt install -y python3.12 python3.12-venv libpq-dev libmagic1 \
       postgresql nginx
   ```

2. **PostgreSQL:**

   ```bash
   sudo -u postgres createuser jobportal --pwprompt
   sudo -u postgres createdb jobportal --owner=jobportal
   ```

3. **App setup:**

   ```bash
   sudo mkdir -p /opt/jobportal && cd /opt/jobportal
   git clone <repo-url> .
   python3.12 -m venv .venv && source .venv/bin/activate
   pip install -r requirements-prod.txt
   cp .env.example .env   # fill in real SECRET_KEY, DATABASE_URL, ALLOWED_HOSTS, EMAIL_*
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   sudo useradd --system --home /opt/jobportal jobportal
   sudo chown -R jobportal:jobportal /opt/jobportal
   ```

4. **Gunicorn via systemd:** copy `deploy/systemd/jobportal.service` to
   `/etc/systemd/system/`, adjust `WorkingDirectory`/`ExecStart` paths if not using `/opt/jobportal`,
   then:

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now jobportal
   sudo systemctl status jobportal   # confirm it's running before proceeding
   ```

5. **Nginx:** copy `deploy/nginx.conf` to `/etc/nginx/sites-available/jobportal`, update the
   `alias /app/staticfiles/;` path to your real `STATIC_ROOT` (`/opt/jobportal/staticfiles/` in this
   layout), symlink it into `sites-enabled/`, then `sudo nginx -t && sudo systemctl reload nginx`.
   The same "no `/media/` location block" discipline from the Docker path's `nginx.conf` applies
   here identically — do not add one.

6. **SSL via certbot:**

   ```bash
   sudo apt install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d yourdomain.com
   ```

   certbot edits the nginx config in place to add the HTTPS server block and redirect —
   re-verify the `/media/` omission survived the edit afterward.

7. **Static/media files:** `collectstatic` (step 3) writes to `STATIC_ROOT`, served directly by
   nginx (step 5). Media files stay under `MEDIA_ROOT`, read only by the Django process itself via
   the SEC-07 authenticated download views — nginx never touches them.

### Verification steps

```bash
curl -I https://yourdomain.com/          # expect 200, and Strict-Transport-Security header present
curl -I http://yourdomain.com/           # expect a 301/302 redirect to https://
curl -I https://yourdomain.com/media/anything   # expect 404 (falls through to Django, not nginx)
```

### Rollback / recovery

Reverting the app: `git checkout <previous-tag>`, then `pip install -r requirements-prod.txt`,
`python manage.py migrate`, and `sudo systemctl restart jobportal`. Database rollback requires a
`pg_dump` backup taken before the change that needs reverting — see Path 1's backup strategy, which
applies identically to a traditional PostgreSQL install.

### Monitoring recommendations

`sudo systemctl status jobportal` and `sudo journalctl -u jobportal -f` for application logs at
minimum. `deploy/systemd/jobportal.service`'s `Restart=on-failure` already provides basic
self-healing. Anything beyond this (structured log aggregation, uptime alerting) is genuinely
optional at this project's scale and not implemented — see `docs/deferred_work.md`.

---

## Path 3: Platform-as-a-Service (Railway / Render / Fly.io)

**[documented, not live-tested — no PaaS account was used for this project; steps below reflect
each platform's own documented, standard Django deployment pattern, adapted to this project's own
settings structure]**

All three platforms follow the same shape for a Django project: connect a git repository, set
environment variables in the platform's dashboard (mirroring `.env.example`'s keys —
`SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`, `EMAIL_*`), provision a managed PostgreSQL add-on
(which the platform gives you a `DATABASE_URL` for directly — set that as the `DATABASE_URL`
environment variable, `prod.py` already expects exactly this format via `env.db("DATABASE_URL")`),
and the platform terminates HTTPS automatically at its own edge — no certbot/nginx config needed,
but `SECURE_PROXY_SSL_HEADER` (already set in `prod.py`, see this guide's own note below) must
match whatever forwarded-proto header the specific platform actually sends; verify against that
platform's own docs before relying on it in production.

- **Static files:** none of these platforms include an nginx-equivalent static file server by
  default (unlike Path 1/2's explicit nginx). The undecided-in-`docs/deferred_work.md` question
  ("nginx vs WhiteNoise") is resolved *for this path specifically*: add `whitenoise` to
  `requirements-prod.txt` and `WhiteNoiseMiddleware` to `MIDDLEWARE` (directly after
  `SecurityMiddleware`) if pursuing this path, since there's no reverse-proxy layer here to serve
  `STATIC_ROOT` the way nginx does in Paths 1/2. Not implemented in this repository, since Paths 1/2
  already have a working static-file story via nginx — a genuine "if you actually pursue this path"
  addition, not a gap in the other two paths.
- **Migrations:** each platform supports a "release command" or "pre-deploy command" hook — set it
  to `python manage.py migrate`.
- **Media files:** the ephemeral filesystem on most PaaS platforms means `MEDIA_ROOT` doesn't
  persist across deploys/restarts — a genuine limitation for this deployment path specifically (not
  Paths 1/2, which use a real, persistent volume). Pursuing this path in earnest would need an
  object-storage backend (`django-storages` + S3-compatible storage) for `Resume`/`Company.logo`/
  `JobSeekerProfile.photo` — not implemented, noted here as a real prerequisite rather than silently
  glossed over.

---

## A note on `SECURE_PROXY_SSL_HEADER`

`jobportal/settings/prod.py` sets `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`.
This tells Django to trust the `X-Forwarded-Proto`
header set by `deploy/nginx.conf`'s `proxy_set_header X-Forwarded-Proto $scheme;` line. **Only
deploy this behind a reverse proxy that's actually in front of Django** (Paths 1 and 2's nginx, or
a PaaS platform's own edge) — never expose gunicorn directly to the internet with this setting
active, since anyone could otherwise spoof the header and defeat `SECURE_SSL_REDIRECT`.
