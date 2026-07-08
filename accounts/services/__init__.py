"""
accounts.services package — split from a single file in M9 Phase 2.

This __init__.py re-exports every public name from the submodules to
preserve backward compatibility with pre-M9 import paths. Every existing
importer (8 files across the codebase) continues to work without
modification.

CRITICAL: the `logger` re-export from `.moderation` is intentional and
required. Two tests in dashboard/tests/test_admin_services.py use
patch("accounts.services.logger.info", ...), which requires
accounts.services.logger to resolve to the real logger instance used by
the moderation functions (not a proxy, not a different logger). Because
this is a re-export (not a copy), `accounts.services.logger` and
`accounts.services.moderation.logger` are the same object — patching one
patches the other. Removing this re-export would break those two tests
with an AttributeError.

`_COMPLETION_CHECKS` (accounts.services.profile) is NOT re-exported here —
verified via a full-repo grep to have zero references outside
accounts/services/profile.py itself. It is a genuine private helper, not
part of the public surface.
"""

from accounts.services.auth import send_verification_email
from accounts.services.moderation import (
    approve_employer,
    logger,
    reactivate_user,
    reject_employer,
    suspend_user,
)
from accounts.services.profile import recalculate_profile_completion

__all__ = [
    "send_verification_email",
    "recalculate_profile_completion",
    "approve_employer",
    "reject_employer",
    "suspend_user",
    "reactivate_user",
    "logger",
]
