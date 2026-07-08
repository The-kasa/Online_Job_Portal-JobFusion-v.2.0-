"""
Business logic for dashboard aggregation.

All functions:
- Are keyword-only (matches services convention across the codebase)
- Return plain dicts (testable, template-friendly)
- Use ORM aggregation exclusively (never Python-level counting)
- Follow Rule 3: annotate(Count/Sum/Avg) MUST chain explicit order_by()
- Follow Rule 6: query counts must remain stable under scale (verified
  by assertNumQueries in tests)

This module is the single source of truth for dashboard stats. The
dashboard app has NO models by architectural decision (docs/07). All
numbers derive from queries against accounts/jobs/applications/companies
models.
"""

import logging
from datetime import timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from accounts.models import EmployerProfile, User
from applications.models import Application, Interview
from companies.models import Company
from core.models import AuditLog
from jobs.models import Job
from jobs.services import annotate_applicant_counts, count_saved_jobs  # M5/M8b-i reuse

logger = logging.getLogger(__name__)


def _days_ago(n: int):
    """
    Timezone-aware datetime representing exactly N days before now.

    Extracted so all "recent X" filters share the same boundary calculation.
    Never use datetime.now() or naive datetimes here — timezone-aware
    matters for tests running in UTC and users in NP (+05:45).
    """
    return timezone.now() - timedelta(days=n)


def _growth_pct(recent: int, prior: int) -> float:
    """
    Percentage change from `prior` to `recent`. 0 if `prior` is 0 (avoids
    ZeroDivisionError; there's no meaningful "% change" from a zero
    baseline, and showing 0 rather than crashing the whole dashboard for
    a brand-new/low-volume platform is the right failure mode here).
    """
    if not prior:
        return 0.0
    return round((recent - prior) / prior * 100, 1)


def _recommended_jobs(*, job_seeker_profile, limit=5):
    """
    Job recommendations for a seeker.

    Strategy:
      1. Base queryset: all currently-open published jobs (status=PUBLISHED
         AND deadline >= today).
      2. If seeker has skills AND base filtered by required_skills yields
         results, return those (top N by -created_at).
      3. Otherwise fall through to the base queryset unnarrowed.

    Uses a single base_qs so the two paths can never drift apart.
    Returns a list (evaluated) to avoid re-querying the fallback.
    """
    today = timezone.localdate()
    base_qs = Job.objects.filter(status=Job.Status.PUBLISHED, deadline__gte=today).select_related(
        "company", "category"
    )

    seeker_skills = job_seeker_profile.skills.all()
    if seeker_skills.exists():
        # distinct() before order_by() is required because required_skills__in
        # produces duplicate Job rows across the M2M join (Rule 3: order_by applied).
        matched = list(
            base_qs.filter(required_skills__in=seeker_skills).distinct().order_by("-created_at")[
                :limit
            ]
        )
        if matched:
            return matched

    return list(base_qs.order_by("-created_at")[:limit])


def get_job_seeker_stats(*, job_seeker_profile) -> dict:
    """
    Dashboard payload for a Job Seeker.

    FR-049: profile completion, applications summary, interviews,
    recommendations, saved jobs.
    """
    profile = job_seeker_profile
    applications = Application.objects.filter(job_seeker=profile)
    total = applications.count()
    shortlisted = applications.filter(status=Application.Status.SHORTLISTED).count()
    rejected = applications.filter(status=Application.Status.REJECTED).count()
    hired = applications.filter(status=Application.Status.HIRED).count()
    active = total - rejected - hired  # active = non-terminal

    # M8b-ii: submitted/under_review broken out separately for the
    # application status chart (FR-051) — not otherwise needed, since
    # active_applications already lumps them together above.
    submitted = applications.filter(status=Application.Status.SUBMITTED).count()
    under_review = applications.filter(status=Application.Status.UNDER_REVIEW).count()

    # Count BEFORE slicing — a sliced queryset can't be re-counted.
    upcoming_qs = Interview.objects.filter(
        application__job_seeker=profile,
        status=Interview.Status.SCHEDULED,
        scheduled_at__gte=timezone.now(),
    )
    upcoming_interviews_count = upcoming_qs.count()
    upcoming_interviews = list(
        upcoming_qs.select_related("application__job__company").order_by("scheduled_at")[:5]
    )

    recent_applications = list(applications.select_related("job__company").order_by("-applied_at")[:5])

    return {
        "profile_completion": profile.profile_completion,
        "total_applications": total,
        "active_applications": active,
        "shortlisted_count": shortlisted,
        "rejected_count": rejected,
        "hired_count": hired,
        "upcoming_interviews_count": upcoming_interviews_count,
        "upcoming_interviews": upcoming_interviews,
        "recent_applications": recent_applications,
        "recommended_jobs": _recommended_jobs(job_seeker_profile=profile),
        # M8b-i: wired to jobs.services.count_saved_jobs. Rule 8 refinement
        # (M8b-i Phase 0): the M6-era stub named core.services as its target,
        # but count_saved_jobs's correct home is jobs/ per docs/08's SavedJob
        # placement — see docs/milestones/M8b-i_completion.md.
        "saved_jobs_count": count_saved_jobs(job_seeker=profile),
        # M8b-ii (FR-051): application status distribution, donut chart data.
        "application_status_chart_data": {
            "labels": ["Submitted", "Under Review", "Shortlisted", "Rejected", "Hired"],
            "counts": [submitted, under_review, shortlisted, rejected, hired],
        },
    }


def get_employer_stats(*, employer_profile) -> dict:
    """
    Dashboard payload for an Employer.

    FR-048: job stats, application stats, recent applicants, interviews,
    top-performing jobs.
    """
    company = employer_profile.company  # OneToOne, safe access
    today = timezone.localdate()

    jobs = Job.objects.filter(company=company)
    total_jobs = jobs.count()
    published_jobs = jobs.filter(status=Job.Status.PUBLISHED).count()
    draft_jobs = jobs.filter(status=Job.Status.DRAFT).count()
    pending_approval_jobs = jobs.filter(status=Job.Status.PENDING_APPROVAL).count()
    archived_jobs = jobs.filter(status=Job.Status.ARCHIVED).count()
    # "Closed": published but the deadline has passed.
    closed_jobs = jobs.filter(status=Job.Status.PUBLISHED, deadline__lt=today).count()
    # M7 Phase 5b: admin-suspended is a distinct semantic bucket from
    # employer-archived (Rule 12) — archived_jobs above correctly excludes
    # these, so without this count they'd be invisible to the employer.
    suspended_jobs = jobs.filter(status=Job.Status.SUSPENDED).count()

    applications = Application.objects.filter(job__company=company)
    total_applications = applications.count()
    new_applications_count = applications.filter(applied_at__gte=_days_ago(7)).count()
    shortlisted_count = applications.filter(status=Application.Status.SHORTLISTED).count()
    hired_count = applications.filter(status=Application.Status.HIRED).count()

    recent_applicants = list(
        applications.select_related("job", "job_seeker__user", "resume").order_by("-applied_at")[:10]
    )

    # M8b-ii (FR-051/FR-060): applications received over the last 30 days,
    # daily counts, for the timeline chart. Rule 3: annotate + explicit
    # order_by chained.
    daily_apps = list(
        applications.filter(applied_at__gte=_days_ago(30))
        .annotate(day=TruncDate("applied_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )

    upcoming_interviews = list(
        Interview.objects.filter(
            application__job__company=company,
            status=Interview.Status.SCHEDULED,
            scheduled_at__gte=timezone.now(),
        )
        .select_related("application__job", "application__job_seeker__user")
        .order_by("scheduled_at")[:5]
    )

    # Top performing jobs — reuse the M5 helper; Rule 3 satisfied at this call
    # site (annotate_applicant_counts itself does not order — see jobs/services.py).
    top_performing_jobs = list(
        annotate_applicant_counts(queryset=jobs).order_by("-applicant_count")[:5]
    )

    return {
        "company": company,
        "total_jobs": total_jobs,
        "published_jobs": published_jobs,
        "draft_jobs": draft_jobs,
        "pending_approval_jobs": pending_approval_jobs,
        "archived_jobs": archived_jobs,
        "closed_jobs": closed_jobs,
        "suspended_jobs": suspended_jobs,
        "total_applications_received": total_applications,
        "new_applications_count": new_applications_count,
        "shortlisted_count": shortlisted_count,
        "hired_count": hired_count,
        "recent_applicants": recent_applicants,
        "upcoming_interviews": upcoming_interviews,
        "top_performing_jobs": top_performing_jobs,
        # M8b-ii (FR-051): applications-over-time line chart data.
        "applications_timeline_chart_data": {
            "labels": [row["day"].isoformat() for row in daily_apps],
            "counts": [row["count"] for row in daily_apps],
        },
    }


def get_admin_stats() -> dict:
    """
    Dashboard payload for an Admin.

    FR-050: platform-wide counts, pending approvals, recent growth.
    """
    user_agg = User.objects.aggregate(
        total=Count("id"),
        job_seekers=Count("id", filter=Q(role=User.Role.JOB_SEEKER)),
        employers=Count("id", filter=Q(role=User.Role.EMPLOYER)),
        verified=Count("id", filter=Q(is_verified=True)),
    )

    # FR-050: suspended users count.
    # M7 Phase 5b: swap complete — is_suspended is now the source of
    # truth (Phase 1 added the field; Phase 2's suspend_user() flips both
    # is_suspended=True AND is_active=False atomically, so is_suspended
    # is the semantically-correct filter for "admin-suspended accounts").
    suspended_users_count = User.objects.filter(is_suspended=True).count()

    pending_employer_approvals = list(
        EmployerProfile.objects.filter(is_approved=False)
        .select_related("user")
        .order_by("user__date_joined")[:10]
    )
    pending_job_approvals = list(
        Job.objects.filter(status=Job.Status.PENDING_APPROVAL)
        .select_related("company", "category")
        .order_by("created_at")[:10]
    )

    total_companies = Company.objects.count()
    total_jobs = Job.objects.count()
    total_published_jobs = Job.objects.filter(status=Job.Status.PUBLISHED).count()
    total_applications = Application.objects.count()

    # 7-day windows via the shared helper — never computed inline per query.
    seven_days_ago = _days_ago(7)
    recent_signups_7d = User.objects.filter(date_joined__gte=seven_days_ago).count()
    recent_jobs_7d = Job.objects.filter(created_at__gte=seven_days_ago).count()
    recent_applications_7d = Application.objects.filter(applied_at__gte=seven_days_ago).count()

    # Jobs by category — Rule 3 satisfied inline (order_by chained after annotate).
    jobs_by_category = {
        row["category__name"]: row["count"]
        for row in (
            Job.objects.filter(status=Job.Status.PUBLISHED)
            .values("category__name")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
    }

    # M10 Phase 1 (admin panel foundation) — growth percentages: last 30
    # days vs the prior 30 days, each a single aggregate with 2 conditional
    # Count(filter=Q(...)) (same shape as user_agg above), not 2 separate
    # .count() calls.
    thirty_days_ago = _days_ago(30)
    sixty_days_ago = _days_ago(60)

    user_growth_agg = User.objects.aggregate(
        recent=Count("id", filter=Q(date_joined__gte=thirty_days_ago)),
        prior=Count("id", filter=Q(date_joined__gte=sixty_days_ago, date_joined__lt=thirty_days_ago)),
    )
    users_growth_pct = _growth_pct(user_growth_agg["recent"], user_growth_agg["prior"])

    job_growth_agg = Job.objects.aggregate(
        recent=Count("id", filter=Q(created_at__gte=thirty_days_ago)),
        prior=Count("id", filter=Q(created_at__gte=sixty_days_ago, created_at__lt=thirty_days_ago)),
    )
    jobs_growth_pct = _growth_pct(job_growth_agg["recent"], job_growth_agg["prior"])

    # "This month" = rolling 30 days, matching the growth window above
    # (not calendar-month boundaries) — one consistent window rather than
    # two different date-bucketing conventions on the same dashboard.
    applications_this_month = Application.objects.filter(applied_at__gte=thirty_days_ago).count()

    twenty_four_hours_ago = _days_ago(1)
    recent_signups_24h = list(
        User.objects.filter(date_joined__gte=twenty_four_hours_ago).order_by("-date_joined")[:5]
    )
    recent_applications_24h = list(
        Application.objects.filter(applied_at__gte=twenty_four_hours_ago)
        .select_related("job_seeker__user", "job", "job__company")
        .order_by("-applied_at")[:5]
    )
    recent_audit_entries_24h = list(
        AuditLog.objects.filter(created_at__gte=twenty_four_hours_ago)
        .select_related("actor")
        .order_by("-created_at")[:5]
    )

    # Separate totals for the sidebar's per-section badges (M10 Phase 1).
    # pending_employer_approvals/pending_job_approvals above are already
    # sliced to [:10] for the dashboard's own "review" lists, so their
    # len() would silently undercount past 10 — these are the real totals.
    pending_employers_count = EmployerProfile.objects.filter(is_approved=False).count()
    pending_jobs_count = Job.objects.filter(status=Job.Status.PENDING_APPROVAL).count()

    return {
        "total_users": user_agg["total"],
        "total_job_seekers": user_agg["job_seekers"],
        "total_employers": user_agg["employers"],
        "verified_users_count": user_agg["verified"],
        "suspended_users_count": suspended_users_count,
        "pending_employer_approvals": pending_employer_approvals,
        "pending_job_approvals": pending_job_approvals,
        "total_companies": total_companies,
        "total_jobs": total_jobs,
        "total_published_jobs": total_published_jobs,
        "total_applications": total_applications,
        "recent_signups_7d": recent_signups_7d,
        "recent_jobs_7d": recent_jobs_7d,
        "recent_applications_7d": recent_applications_7d,
        "jobs_by_category": jobs_by_category,
        # M8b-ii (FR-051): jobs-by-category bar chart data. Zero new
        # queries — restructures the dict above, which is already
        # ordered by -count (Rule 3), so labels/counts stay in sync.
        "jobs_by_category_chart_data": {
            "labels": list(jobs_by_category.keys()),
            "counts": list(jobs_by_category.values()),
        },
        # M10 Phase 1 additions below — 8 new queries total (documented in
        # dashboard/tests/test_services.py::test_query_count_bounded).
        "users_growth_pct": users_growth_pct,
        "jobs_growth_pct": jobs_growth_pct,
        "applications_this_month": applications_this_month,
        "recent_signups_24h": recent_signups_24h,
        "recent_applications_24h": recent_applications_24h,
        "recent_audit_entries_24h": recent_audit_entries_24h,
        "pending_employers_count": pending_employers_count,
        "pending_jobs_count": pending_jobs_count,
    }


# ═══════════════════════════════════════════════════════════════
# M8b-iii — Reports (FR-058/FR-059)
# ═══════════════════════════════════════════════════════════════
#
# Each report function returns a dict shaped for both HTML rendering
# and CSV export: 'labels'/'counts' match M8b-ii's chart data
# convention; 'total' and 'csv_rows' are report-specific additions.
#
# Rule 8 (M8b-ii Phase 1 refinement): the TruncDate + Count + order_by
# aggregate pattern is now used 4 times in this module (get_employer_
# stats' daily_apps, plus these 3 report functions). Kept inline
# rather than extracted to a shared helper — 4 call sites is under
# the 5-6 threshold where extraction starts paying for itself, and
# each call site's model/date field differs enough that a shared
# helper would need a wide parameter surface for little savings.


def get_user_growth_report(*, date_from, date_to):
    """
    FR-058: new user registrations per day over [date_from, date_to].

    Args:
        date_from: date (inclusive lower bound)
        date_to: date (inclusive upper bound)

    Returns:
        dict with 'labels' (ISO date strings), 'counts' (int per day),
        'total' (int, sum of counts), 'csv_rows' (list of
        [date_str, count] pairs for CSV export).
    """
    daily = list(
        User.objects.filter(
            date_joined__date__gte=date_from,
            date_joined__date__lte=date_to,
        )
        .annotate(day=TruncDate("date_joined"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")  # Rule 3: annotate + explicit order_by
    )
    counts = [row["count"] for row in daily]
    return {
        "labels": [row["day"].isoformat() for row in daily],
        "counts": counts,
        "total": sum(counts),
        "csv_rows": [[row["day"].isoformat(), row["count"]] for row in daily],
    }


def get_job_postings_report(*, date_from, date_to):
    """
    FR-058: new job postings per day over [date_from, date_to].

    Same shape as get_user_growth_report — see that docstring.
    """
    daily = list(
        Job.objects.filter(
            created_at__date__gte=date_from,
            created_at__date__lte=date_to,
        )
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    counts = [row["count"] for row in daily]
    return {
        "labels": [row["day"].isoformat() for row in daily],
        "counts": counts,
        "total": sum(counts),
        "csv_rows": [[row["day"].isoformat(), row["count"]] for row in daily],
    }


def get_application_volume_report(*, date_from, date_to):
    """
    FR-058: new applications submitted per day over [date_from, date_to].

    Same shape as get_user_growth_report — see that docstring.
    """
    daily = list(
        Application.objects.filter(
            applied_at__date__gte=date_from,
            applied_at__date__lte=date_to,
        )
        .annotate(day=TruncDate("applied_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    counts = [row["count"] for row in daily]
    return {
        "labels": [row["day"].isoformat() for row in daily],
        "counts": counts,
        "total": sum(counts),
        "csv_rows": [[row["day"].isoformat(), row["count"]] for row in daily],
    }
