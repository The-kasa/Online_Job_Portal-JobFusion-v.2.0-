from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailVerificationTokenGenerator(PasswordResetTokenGenerator):
    """Same signed-token mechanism Django uses for password resets, keyed
    additionally on is_active so a token is invalidated once it's been used
    (activation flips is_active to True)."""

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}{user.is_active}{timestamp}"


email_verification_token = EmailVerificationTokenGenerator()
