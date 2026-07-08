"""
Authentication-related services for the accounts app.

Covers:
- Email verification (M2, FR-002)

Password reset (FR-006, FR-069, FR-070) intentionally reuses Django's built-in
auth views/tokens (see accounts/urls.py) rather than reimplementing them here —
email verification below has no Django built-in equivalent, so it is custom.
"""

from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.utils import email_verification_token


def send_verification_email(user, request):
    """Emails a signed, expiring activation link (FR-002).

    Kept out of the view so registration and "resend verification" can both
    call the same logic without duplicating the token/email construction.
    """
    uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
    token = email_verification_token.make_token(user)
    domain = get_current_site(request).domain
    path = reverse("accounts:verify_email", kwargs={"uidb64": uidb64, "token": token})
    verify_url = f"http://{domain}{path}"

    message = render_to_string(
        "accounts/emails/verify_email.txt",
        {"user": user, "verify_url": verify_url},
    )
    send_mail(
        subject="Verify your JobFusion account",
        message=message,
        from_email=None,
        recipient_list=[user.email],
    )
