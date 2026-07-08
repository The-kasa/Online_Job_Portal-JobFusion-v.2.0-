from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from accounts.models import User


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    """
    M10: SOCIALACCOUNT_AUTO_SIGNUP=True skips allauth's own intermediate
    signup page entirely, which means there's no step where a social
    signup could choose "job seeker" vs "employer" the way the ordinary
    RegistrationForm does. Without this override, a Google/Facebook
    signup gets User.role's unset default (empty string) — no
    JobSeekerProfile/EmployerProfile gets created (accounts.signals.
    create_role_profile only fires for a recognized role), and
    dashboard.views.DashboardRedirectView's defensive fallback bounces an
    unrecognized role straight back to the login page. That's not a
    crash, but it is an account a user can never actually use.

    Defaulting new social signups to job seeker is a deliberate, narrow
    fix for that gap — employer accounts still require the company
    details captured in RegistrationForm, so they stay on the ordinary
    password-based registration path.
    """

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        if not user.role:
            user.role = User.Role.JOB_SEEKER
        return user
