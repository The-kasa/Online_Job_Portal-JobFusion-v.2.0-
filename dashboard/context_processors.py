"""
Dashboard context processors.

Variables injected into every template's context:

- unread_notifications_count: REAL (M8a). Queries
  notifications.services.count_unread() — one indexed SELECT for
  authenticated users, zero queries for anonymous ones.

- pending_approvals_count / pending_employers_count / pending_jobs_count:
  REAL for admin users, 0 for everyone else. The combined count feeds the
  navbar's moderation-queue badge (shown on every page, not just admin
  routes — an admin browsing the public site should still see their
  workload at a glance); the two split counts feed the M10 admin sidebar's
  per-section badges (dashboard/templates/dashboard/admin/_sidebar.html).

All are safe on unauthenticated requests (return 0, no queries).
"""

from accounts.models import EmployerProfile, User
from jobs.models import Job
from notifications.services import count_unread


def notifications_context(request):
    """
    Injects unread_notifications_count into every template's context.

    Consumed by templates/includes/navbar.html to render the bell badge
    for authenticated users. Returns 0 for anonymous requests — no query
    fires, count_unread() short-circuits on unauthenticated users.
    """
    return {"unread_notifications_count": count_unread(user=request.user)}


def admin_workload_context(request):
    """
    Inject pending_approvals_count (+ split counts) for admin users.

    Deliberately NOT restricted to /dashboard/admin/ routes — the combined
    count already feeds the navbar badge globally (existing M7 behavior);
    adding a path guard here would silently break that outside admin
    routes. M10 Phase 1's split counts are zero extra queries (both were
    already being computed for the combined total) — the dict just grows,
    exactly as this function's docstring anticipated before that need
    actually arrived.
    """
    user = request.user
    if not user.is_authenticated or user.role != User.Role.ADMIN:
        return {"pending_approvals_count": 0, "pending_employers_count": 0, "pending_jobs_count": 0}

    # Rule 3 does not apply here — no annotate(), just two indexed counts.
    pending_employers = EmployerProfile.objects.filter(is_approved=False).count()
    pending_jobs = Job.objects.filter(status=Job.Status.PENDING_APPROVAL).count()
    return {
        "pending_approvals_count": pending_employers + pending_jobs,
        "pending_employers_count": pending_employers,
        "pending_jobs_count": pending_jobs,
    }
