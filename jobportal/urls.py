from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    # M10: django-allauth, mounted at /auth/ rather than /accounts/ — our
    # own accounts app already owns /accounts/login/, /accounts/logout/,
    # /accounts/signup/-equivalent (register/) etc.; mounting allauth at
    # the same prefix would collide with those exact paths. Only the
    # provider-specific OAuth entry points (google/login/,
    # facebook/login/callback/) are actually used from templates via
    # {% provider_login_url %} — allauth's own generic login/logout/signup
    # views at this prefix are unused, since our own accounts app's are
    # still what's linked everywhere.
    path("auth/", include("allauth.urls")),
    path("applications/", include("applications.urls")),
    path("companies/", include("companies.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("jobs/", include("jobs.urls")),
    path("notifications/", include("notifications.urls")),
    path("", include("core.urls")),
]

# M9 Phase 5b-ii (SEC-07): direct MEDIA_URL access disabled, in dev as well
# as prod, to match production security posture. Resumes/photos/logos are
# now served exclusively via controlled views: accounts:resume_download,
# accounts:profile_photo, companies:company_logo. Do not re-add
# `if settings.DEBUG: urlpatterns += static(...)` here — it would bypass
# every one of those views' access checks.
