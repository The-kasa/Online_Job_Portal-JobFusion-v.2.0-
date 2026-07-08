import sys
import tempfile

from .base import *  # noqa: F401,F403
from .base import BASE_DIR, env

DEBUG = True
ALLOWED_HOSTS = ["*"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Prints emails (verification, password reset) to the console instead of sending them.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@jobportal.local")

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Test-only overrides. dev.py doubles as both the real local `runserver`
# settings module and the settings used for `manage.py test` (no separate
# test settings module exists) — everything in this block fires only for
# the latter.
if "test" in sys.argv:
    # SEC-09 (M9 Phase 5b-iii): axes is disabled for the general automated
    # test suite so ordinary tests (repeated failed-login fixtures, multiple
    # test methods reusing the same username/IP) don't trip unrelated
    # lockouts. Real rate limiting stays on for actual `runserver` dev use.
    # Axes-specific behavior is tested with `@override_settings(AXES_ENABLED=True)`
    # in accounts/tests/test_axes.py.
    AXES_ENABLED = False

    # M9 Phase 6.5: redirect MEDIA_ROOT to a fresh temp directory so test
    # fixtures (SimpleUploadedFile/ContentFile uploads in resume, photo, and
    # logo tests) don't accumulate in the real dev media/ directory. Mirrors
    # the same sys.argv-gated test-isolation pattern as AXES_ENABLED above.
    # The OS reclaims /tmp on reboot; no explicit teardown is needed here.
    MEDIA_ROOT = tempfile.mkdtemp(prefix="jobportal_test_media_")
else:
    # M10: relaxed rate limiting for real local `runserver` use only.
    # base.py sets AXES_FAILURE_LIMIT=5, AXES_COOLOFF_TIME=1 (hour) for
    # production; those values make repeated manual testing/demo prep
    # painful (a typo'd password can mean an hour-long lockout).
    #
    # Deliberately in this `else` branch, not unconditionally at module
    # level: accounts/tests/test_axes.py's @override_settings(AXES_ENABLED=True)
    # only overrides AXES_ENABLED, not AXES_FAILURE_LIMIT/AXES_COOLOFF_TIME —
    # those tests hardcode assumptions tied to the real limit of 5 (e.g.
    # "the 5th failed login triggers lockout"). Placing the relaxed values
    # here means test runs still get AXES_ENABLED=False above (axes fully
    # disabled, these two values never come into play), while only real
    # `runserver` use sees the relaxed threshold/cooldown. Rate limiting
    # stays demonstrably active (AXES_ENABLED is still True, inherited from
    # base.py) — just tolerant enough for normal local use.
    AXES_FAILURE_LIMIT = 20
    AXES_COOLOFF_TIME = 0.05  # ~3 minutes
