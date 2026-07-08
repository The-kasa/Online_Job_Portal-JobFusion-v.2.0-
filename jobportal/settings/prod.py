from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

# Expects DATABASE_URL=postgres://user:password@host:port/dbname in .env
DATABASES = {"default": env.db("DATABASE_URL")}

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@jobportal.local")

# NFR-SEC-12: enforce HTTPS/secure cookies/HSTS in production
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True

# M10 deployment fix: without this, SECURE_SSL_REDIRECT=True causes an
# infinite redirect loop the moment a reverse proxy (nginx, in
# docker-compose.yml/deploy/nginx.conf) terminates SSL and forwards to
# gunicorn over plain HTTP internally — Django can't otherwise tell the
# original client request was HTTPS. Only trust this header from a proxy
# that's actually in front of Django (never expose gunicorn directly to
# the internet), since a client could otherwise spoof it.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
