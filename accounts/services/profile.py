"""
Profile-management services for the accounts app.

Covers:
- Profile completion calculation (M3, FR-017)
"""

# Weighted equally; each check is a cheap existence/truthiness test so this can
# run on every profile-related save without a noticeable cost (FR-017).
_COMPLETION_CHECKS = (
    lambda profile: bool(profile.photo),
    lambda profile: bool(profile.bio),
    lambda profile: bool(profile.address),
    lambda profile: profile.date_of_birth is not None,
    lambda profile: profile.skills.exists(),
    lambda profile: profile.education.exists(),
    lambda profile: profile.experience.exists(),
    lambda profile: profile.resumes.filter(is_active=True).exists(),
)


def recalculate_profile_completion(profile):
    """Recomputes and persists JobSeekerProfile.profile_completion (FR-017).

    Called after any save to the profile itself or any of its related
    education/experience/resume rows, since completion depends on all of them.
    """
    completed = sum(1 for check in _COMPLETION_CHECKS if check(profile))
    percentage = round(completed / len(_COMPLETION_CHECKS) * 100)
    if percentage != profile.profile_completion:
        profile.profile_completion = percentage
        profile.save(update_fields=["profile_completion"])
    return percentage
