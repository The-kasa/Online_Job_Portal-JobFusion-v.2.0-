"""
Shared settings for jobportal, imported by settings/dev.py and settings/prod.py.
See docs/07_architecture.md for the rationale behind the settings split.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

# SEC-11 (M9 Phase 5a): SECRET_KEY must come from the environment. No
# fallback — a missing SECRET_KEY should fail startup loudly (raises
# ImproperlyConfigured), not silently run with an insecure default.
SECRET_KEY = env("SECRET_KEY")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",  # required by django-allauth (M10)
    "axes",  # django-axes for login rate limiting (SEC-09 — M9 Phase 5b-iii)
    # M10: django-allauth (Google + Facebook OAuth login)
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.facebook",
    # project apps
    "core",
    "accounts",
    "companies",
    "jobs",
    "applications",
    "notifications",
    "dashboard",
]

SITE_ID = 1

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # M10: required by django-allauth (sets request.allauth) — must come
    # after AuthenticationMiddleware, which it depends on for request.user.
    "allauth.account.middleware.AccountMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # SEC-09 (M9 Phase 5b-iii): must be the LAST middleware per django-axes'
    # own documented requirement — it needs to see the response produced by
    # every other middleware (including AuthenticationMiddleware) first.
    "axes.middleware.AxesMiddleware",
]

# SEC-09 (M9 Phase 5b-iii): axes' backend must run before ModelBackend so it
# can block an authentication attempt before Django's own backend checks the
# password — verified class name against the installed django-axes version
# (AxesStandaloneBackend, current since django-axes 5.0; AxesModelBackend
# was the pre-5.0 name).
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
    # M10: required by django-allauth for social login authentication.
    "allauth.account.auth_backends.AuthenticationBackend",
]

ROOT_URLCONF = "jobportal.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "dashboard.context_processors.notifications_context",
                "dashboard.context_processors.admin_workload_context",
            ],
        },
    },
]

WSGI_APPLICATION = "jobportal.wsgi.application"
ASGI_APPLICATION = "jobportal.asgi.application"

AUTH_USER_MODEL = "accounts.User"

# SEC-04 (M9 Phase 5a): Argon2 is the primary hasher for new passwords;
# PBKDF2/BCrypt variants retained so existing hashes keep verifying —
# Django transparently re-hashes to the first hasher on next successful
# login, no forced password resets needed.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# accounts app auth flow (docs/02_functional_requirements.md, Authentication Module)
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:redirect_after_login"
LOGOUT_REDIRECT_URL = "accounts:login"

# NFR-SEC-08: idle session timeout
SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=60 * 60 * 2)  # 2 hours
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False  # overridden per-login when "Remember Me" is unchecked

MAX_RESUME_UPLOAD_SIZE_MB = env.int("MAX_RESUME_UPLOAD_SIZE_MB", default=5)
MAX_IMAGE_UPLOAD_SIZE_MB = env.int("MAX_IMAGE_UPLOAD_SIZE_MB", default=2)

# ─── Rate limiting via django-axes (SEC-09 — M9 Phase 5b-iii) ─────
# Protects the login endpoint from brute-force attacks. Failures tracked
# per-username AND per-IP independently (AXES_LOCKOUT_PARAMETERS below);
# lockout fires when EITHER dimension exceeds AXES_FAILURE_LIMIT. django-axes'
# own default handler (AxesDatabaseHandler) persists attempts in the DB, not
# the cache framework — no CACHES configuration is required for this.
AXES_ENABLED = True
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1  # hours
AXES_LOCK_OUT_AT_FAILURE = True
AXES_RESET_ON_SUCCESS = True
# Django's own axes_check system check warns if "ip_address" is absent here
# (omitting it lets an attacker bypass rate limits by rotating usernames).
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]

# ─── django-allauth (M10: Google + Facebook OAuth login) ──────────
# Deliberately does NOT set LOGIN_REDIRECT_URL or ACCOUNT_LOGOUT_REDIRECT_URL
# here — both already exist above (LOGIN_REDIRECT_URL, LOGOUT_REDIRECT_URL)
# and allauth falls back to Django's own LOGOUT_REDIRECT_URL when
# ACCOUNT_LOGOUT_REDIRECT_URL isn't set (verified against
# allauth/account/app_settings.py before relying on it) — a social login
# lands in exactly the same place a password login does, with no change to
# either existing, tested redirect flow.
ACCOUNT_EMAIL_VERIFICATION = "none"  # verification removed system-wide (M10)
ACCOUNT_LOGIN_METHODS = {"username", "email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "username*", "password1*", "password2*"]
ACCOUNT_UNIQUE_EMAIL = True

SOCIALACCOUNT_AUTO_SIGNUP = True  # skip allauth's own intermediate signup page
SOCIALACCOUNT_EMAIL_VERIFICATION = "none"
# Defaults new social signups to role=job_seeker — see accounts/adapters.py
# for why this is needed (auto-signup has no role-choice step).
SOCIALACCOUNT_ADAPTER = "accounts.adapters.SocialAccountAdapter"

SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online"},
        "OAUTH_PKCE_ENABLED": True,
    },
    "facebook": {
        "METHOD": "oauth2",
        "SCOPE": ["email", "public_profile"],
        "FIELDS": ["id", "email", "name", "first_name", "last_name"],
    },
}
