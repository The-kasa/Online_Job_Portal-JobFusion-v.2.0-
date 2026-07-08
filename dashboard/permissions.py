"""
Dashboard permissions.

All three role mixins live in accounts/permissions.py and are re-exported
here so dashboard views import from their own app namespace. This is a
deliberate extension point — if we ever need dashboard-specific permission
logic (e.g., IsApprovedEmployerMixin composing EmployerRequiredMixin with
an is_approved check), it lives here rather than bloating accounts/.

RULE 8: prior-milestone extension points are load-bearing. accounts/
permissions.py already exports the mixins; this module is the M6-side
seam that mirrors that.
"""

from accounts.permissions import (  # noqa: F401
    AdminRequiredMixin,
    EmployerRequiredMixin,
    JobSeekerRequiredMixin,
)
