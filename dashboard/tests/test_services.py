from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.services import suspend_user
from applications.models import Application, Interview
from applications.tests.factories import (
    make_admin,
    make_application,
    make_employer,
    make_job,
    make_job_category,
    make_seeker,
)
from core.models import Skill
from dashboard.services import (
    _days_ago,
    _recommended_jobs,
    get_admin_stats,
    get_employer_stats,
    get_job_seeker_stats,
)
from jobs.models import Job


class DaysAgoHelperTests(TestCase):
    def test_returns_timezone_aware_datetime(self):
        """_days_ago must return a timezone-aware datetime, never naive."""
        self.assertTrue(timezone.is_aware(_days_ago(7)))

    def test_seven_days_ago_is_within_1_hour_tolerance(self):
        """Sanity: (now - _days_ago(7)) is within 6d23h..7d1h."""
        delta = timezone.now() - _days_ago(7)
        self.assertGreaterEqual(delta, timedelta(days=6, hours=23))
        self.assertLessEqual(delta, timedelta(days=7, hours=1))


class RecommendedJobsTests(TestCase):
    def test_skill_matched_jobs_returned_when_seeker_has_skills(self):
        """FR-049: recommendations prefer jobs matching the seeker's skills."""
        seeker = make_seeker()
        skill = Skill.objects.create(name="Django")
        seeker.job_seeker_profile.skills.add(skill)

        employer = make_employer()
        matching_job = make_job(employer=employer, title="Django Dev")
        matching_job.required_skills.add(skill)
        make_job(employer=employer, title="Unrelated Job")

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(result, [matching_job])

    def test_fallback_to_newest_when_seeker_has_no_skills(self):
        """No skills on the seeker -> falls through to newest published jobs."""
        seeker = make_seeker()
        employer = make_employer()
        job = make_job(employer=employer, title="Any Job")

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(result, [job])

    def test_fallback_to_newest_when_skill_match_yields_zero(self):
        """Seeker has skills, but no published job requires them — falls
        through to the base_qs order_by(-created_at), not an empty list."""
        seeker = make_seeker()
        skill = Skill.objects.create(name="Rust")
        seeker.job_seeker_profile.skills.add(skill)

        employer = make_employer()
        job = make_job(employer=employer, title="No Skill Match")

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(result, [job])

    def test_only_published_jobs_recommended(self):
        """Draft/pending/archived/rejected jobs never appear."""
        seeker = make_seeker()
        employer = make_employer()
        make_job(employer=employer, status=Job.Status.DRAFT, title="Draft Job")
        make_job(employer=employer, status=Job.Status.PENDING_APPROVAL, title="Pending Job")
        make_job(employer=employer, status=Job.Status.ARCHIVED, title="Archived Job")
        make_job(employer=employer, status=Job.Status.REJECTED, title="Rejected Job")
        published = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Published Job")

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(result, [published])

    def test_expired_jobs_excluded(self):
        """deadline < today -> not in recommendations."""
        seeker = make_seeker()
        employer = make_employer()
        job = make_job(employer=employer, title="Expiring Job")
        Job.objects.filter(pk=job.pk).update(deadline=timezone.localdate() - timedelta(days=1))

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(result, [])

    def test_no_duplicates_from_m2m_join(self):
        """A job with 2 skills the seeker has must appear ONCE, not twice —
        exercises the .distinct() fix for the M2M join fan-out."""
        seeker = make_seeker()
        skill_a = Skill.objects.create(name="Python")
        skill_b = Skill.objects.create(name="Django")
        seeker.job_seeker_profile.skills.add(skill_a, skill_b)

        employer = make_employer()
        job = make_job(employer=employer, title="Multi Skill Job")
        job.required_skills.add(skill_a, skill_b)

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(result, [job])

    def test_result_capped_at_limit(self):
        """Seed 10 matching jobs, expect exactly 5 returned (default limit)."""
        seeker = make_seeker()
        skill = Skill.objects.create(name="Go")
        seeker.job_seeker_profile.skills.add(skill)
        employer = make_employer()
        for i in range(10):
            job = make_job(employer=employer, title=f"Go Job {i}")
            job.required_skills.add(skill)

        result = _recommended_jobs(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(len(result), 5)


class JobSeekerStatsTests(TestCase):
    def test_empty_state_returns_zeros(self):
        """New seeker, no applications, no interviews — all zero, no exceptions."""
        seeker = make_seeker()
        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(stats["total_applications"], 0)
        self.assertEqual(stats["active_applications"], 0)
        self.assertEqual(stats["shortlisted_count"], 0)
        self.assertEqual(stats["rejected_count"], 0)
        self.assertEqual(stats["hired_count"], 0)
        self.assertEqual(stats["upcoming_interviews_count"], 0)
        self.assertEqual(stats["upcoming_interviews"], [])
        self.assertEqual(stats["recent_applications"], [])
        self.assertEqual(stats["saved_jobs_count"], 0)

    def test_application_counts_correct(self):
        """Seed 5 apps (1 submitted, 2 shortlisted, 1 rejected, 1 hired).
        total=5, active=3, shortlisted=2, rejected=1, hired=1."""
        seeker = make_seeker()
        employer = make_employer()
        statuses = [
            Application.Status.SUBMITTED,
            Application.Status.SHORTLISTED,
            Application.Status.SHORTLISTED,
            Application.Status.REJECTED,
            Application.Status.HIRED,
        ]
        for i, status in enumerate(statuses):
            job = make_job(employer=employer, title=f"J{i}")
            make_application(job=job, seeker=seeker, status=status)

        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(stats["total_applications"], 5)
        self.assertEqual(stats["active_applications"], 3)
        self.assertEqual(stats["shortlisted_count"], 2)
        self.assertEqual(stats["rejected_count"], 1)
        self.assertEqual(stats["hired_count"], 1)

    def test_upcoming_interviews_only_future_scheduled(self):
        """Seed 1 past interview, 1 future scheduled, 1 future cancelled.
        Only the future-scheduled one appears."""
        seeker = make_seeker()
        employer = make_employer()
        app1 = make_application(job=make_job(employer=employer, title="Past"), seeker=seeker)
        app2 = make_application(job=make_job(employer=employer, title="Future"), seeker=seeker)
        app3 = make_application(job=make_job(employer=employer, title="Cancelled"), seeker=seeker)

        Interview.objects.create(
            application=app1,
            scheduled_at=timezone.now() - timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/a",
        )
        future_interview = Interview.objects.create(
            application=app2,
            scheduled_at=timezone.now() + timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/b",
        )
        Interview.objects.create(
            application=app3,
            scheduled_at=timezone.now() + timedelta(days=1),
            mode=Interview.Mode.REMOTE,
            location_or_link="https://example.com/c",
            status=Interview.Status.CANCELLED,
        )

        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(stats["upcoming_interviews"], [future_interview])

    def test_upcoming_interviews_count_matches_before_slicing(self):
        """Phase 1 bug guard: count computed before slice, not after.
        Seed 7 future interviews, expect count=7, list length=5."""
        seeker = make_seeker()
        employer = make_employer()
        for i in range(7):
            app = make_application(job=make_job(employer=employer, title=f"Interview Job {i}"), seeker=seeker)
            Interview.objects.create(
                application=app,
                scheduled_at=timezone.now() + timedelta(days=i + 1),
                mode=Interview.Mode.REMOTE,
                location_or_link="https://example.com",
            )

        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(stats["upcoming_interviews_count"], 7)
        self.assertEqual(len(stats["upcoming_interviews"]), 5)

    def test_recent_applications_top_5_by_applied_at(self):
        """6 applications seeded; only the 5 most recent appear, newest first."""
        seeker = make_seeker()
        employer = make_employer()
        apps = []
        for i in range(6):
            job = make_job(employer=employer, title=f"Recent Job {i}")
            app = make_application(job=job, seeker=seeker)
            Application.objects.filter(pk=app.pk).update(applied_at=timezone.now() - timedelta(days=i))
            apps.append(app)

        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        recent_ids = [a.pk for a in stats["recent_applications"]]
        expected_ids = [a.pk for a in apps[:5]]  # apps[0] is most recent (0 days ago)
        self.assertEqual(recent_ids, expected_ids)

    def test_saved_jobs_count_zero_when_no_saved_jobs(self):
        """FR-078: saved_jobs_count reflects actual saved jobs, not a
        stub. Fresh profile with no SavedJob rows -> count is 0."""
        seeker = make_seeker()
        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(stats["saved_jobs_count"], 0)

    def test_saved_jobs_count_reflects_actual_saves(self):
        """FR-078: saved_jobs_count increases when the user saves jobs.
        Companion to test_saved_jobs_count_zero_when_no_saved_jobs —
        verifies the count changes with real save activity, not just
        the zero default state."""
        from jobs.services import save_job

        seeker = make_seeker()
        employer = make_employer()
        for i in range(3):
            job = make_job(employer=employer, status=Job.Status.PUBLISHED, title=f"Save {i}")
            save_job(job_seeker=seeker.job_seeker_profile, job=job)

        stats = get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)
        self.assertEqual(stats["saved_jobs_count"], 3)

    def test_query_count_bounded(self):
        """Rule 6: get_job_seeker_stats query count (service-layer, not a
        view) with 10 applications across 10 jobs + 5 interviews seeded.
        This seeker has no skills, so _recommended_jobs takes the
        no-skill-match fallback path (2 queries, not the skill-matched
        path's 3). Query breakdown (12 total, was 10 pre-M8b-ii):
          1. total .count()
          2. shortlisted .count()
          3. rejected .count()
          4. hired .count()
          5. submitted .count() (NEW in M8b-ii — application status chart)
          6. under_review .count() (NEW in M8b-ii — application status chart)
          7. upcoming interviews .count() (pre-slice)
          8. upcoming interviews slice (select_related)
          9. recent applications slice (select_related)
          10. seeker skills .exists() check (_recommended_jobs — no
              skills, short-circuits to the fallback path)
          11. base_qs fallback slice (select_related)
          12. saved jobs .count() (M8b-i — jobs.services.count_saved_jobs)
        Rule 15: submitted/under_review fire right after hired (positions
        5-6), not after saved_jobs_count, because that's where they sit in
        get_job_seeker_stats's source — verified against a real captured
        query trace, not assumed from source order intuition alone.
        Constant regardless of the 10/5 row counts seeded (not O(n))."""
        seeker = make_seeker()
        employer = make_employer()
        for i in range(10):
            job = make_job(employer=employer, title=f"Bounded Job {i}")
            make_application(job=job, seeker=seeker)
        for i in range(5):
            job = make_job(employer=employer, title=f"Interview Job {i}")
            app = make_application(job=job, seeker=seeker)
            Interview.objects.create(
                application=app,
                scheduled_at=timezone.now() + timedelta(days=i + 1),
                mode=Interview.Mode.REMOTE,
                location_or_link="https://example.com",
            )

        with self.assertNumQueries(12):
            get_job_seeker_stats(job_seeker_profile=seeker.job_seeker_profile)


class SeekerChartDataTests(TestCase):
    """M8b-ii (FR-051/FR-060): application status distribution chart data
    embedded in get_job_seeker_stats' output."""

    def test_application_status_chart_data_in_output(self):
        """Chart data key present in service output."""
        profile = make_seeker().job_seeker_profile
        stats = get_job_seeker_stats(job_seeker_profile=profile)
        self.assertIn("application_status_chart_data", stats)

    def test_application_status_chart_data_structure(self):
        """labels/counts present, same length, counts are ints."""
        profile = make_seeker().job_seeker_profile
        stats = get_job_seeker_stats(job_seeker_profile=profile)
        chart = stats["application_status_chart_data"]
        self.assertIn("labels", chart)
        self.assertIn("counts", chart)
        self.assertEqual(len(chart["labels"]), len(chart["counts"]))
        for c in chart["counts"]:
            self.assertIsInstance(c, int)

    def test_chart_data_labels_match_status_choices_in_fixed_order(self):
        """Rule 12: labels are the 5 Application.Status display values,
        in the fixed order the frontend's color palette assumes."""
        profile = make_seeker().job_seeker_profile
        stats = get_job_seeker_stats(job_seeker_profile=profile)
        chart = stats["application_status_chart_data"]
        self.assertEqual(
            chart["labels"],
            ["Submitted", "Under Review", "Shortlisted", "Rejected", "Hired"],
        )

    def test_chart_counts_reflect_actual_applications(self):
        """2 submitted + 1 hired -> counts[0]==2, counts[4]==1,
        remaining statuses 0."""
        seeker = make_seeker()
        employer = make_employer()
        for i in range(2):
            job = make_job(employer=employer, title=f"Submitted Job {i}")
            make_application(
                job=job, seeker=seeker, status=Application.Status.SUBMITTED
            )
        make_application(
            job=make_job(employer=employer, title="Hired Job"),
            seeker=seeker,
            status=Application.Status.HIRED,
        )

        profile = seeker.job_seeker_profile
        stats = get_job_seeker_stats(job_seeker_profile=profile)
        chart = stats["application_status_chart_data"]
        self.assertEqual(chart["counts"], [2, 0, 0, 0, 1])

    def test_empty_state_chart_data_all_zeros(self):
        """Rule 16: fresh seeker, no applications -> all 5 counts are 0,
        labels still fully present (not an empty list)."""
        profile = make_seeker().job_seeker_profile
        stats = get_job_seeker_stats(job_seeker_profile=profile)
        chart = stats["application_status_chart_data"]
        self.assertEqual(chart["counts"], [0, 0, 0, 0, 0])
        self.assertEqual(len(chart["labels"]), 5)


class EmployerStatsTests(TestCase):
    def test_empty_state_returns_zeros(self):
        employer = make_employer()
        stats = get_employer_stats(employer_profile=employer.employer_profile)
        self.assertEqual(stats["total_jobs"], 0)
        self.assertEqual(stats["total_applications_received"], 0)
        self.assertEqual(stats["recent_applicants"], [])
        self.assertEqual(stats["upcoming_interviews"], [])
        self.assertEqual(stats["top_performing_jobs"], [])

    def test_only_own_company_jobs_counted(self):
        """Employer A has 3 jobs, Employer B has 5. get_employer_stats(A)
        returns total_jobs=3, not 8."""
        employer_a = make_employer("employer_a")
        employer_b = make_employer("employer_b")
        for i in range(3):
            make_job(employer=employer_a, title=f"A Job {i}")
        for i in range(5):
            make_job(employer=employer_b, title=f"B Job {i}")

        stats = get_employer_stats(employer_profile=employer_a.employer_profile)
        self.assertEqual(stats["total_jobs"], 3)

    def test_closed_jobs_are_published_with_past_deadline(self):
        """closed_jobs = status=PUBLISHED AND deadline < today.
        A published-future-deadline job is NOT closed.
        A draft-past-deadline job is NOT closed."""
        employer = make_employer()
        future_published = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Future Published")
        past_draft = make_job(employer=employer, status=Job.Status.DRAFT, title="Past Draft")
        Job.objects.filter(pk=past_draft.pk).update(deadline=timezone.localdate() - timedelta(days=1))
        past_published = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Past Published")
        Job.objects.filter(pk=past_published.pk).update(deadline=timezone.localdate() - timedelta(days=1))

        stats = get_employer_stats(employer_profile=employer.employer_profile)
        self.assertEqual(stats["closed_jobs"], 1)
        self.assertIsNotNone(future_published)  # keep reference, not counted as closed

    def test_new_applications_count_last_7_days(self):
        """Applications applied 3, 5, 8, and 10 days ago.
        new_applications_count should equal 2 (the ones <= 7 days)."""
        employer = make_employer()
        job = make_job(employer=employer)
        for i, days_ago in enumerate([3, 5, 8, 10]):
            seeker = make_seeker(f"new_apps_seeker_{i}")
            app = make_application(job=job, seeker=seeker)
            Application.objects.filter(pk=app.pk).update(
                applied_at=timezone.now() - timedelta(days=days_ago)
            )

        stats = get_employer_stats(employer_profile=employer.employer_profile)
        self.assertEqual(stats["new_applications_count"], 2)

    def test_top_performing_jobs_ordered_by_applicant_count_desc(self):
        """Rule 3: annotate + explicit order_by verified.
        Seed 3 jobs with 5, 2, 8 applicants respectively.
        top_performing_jobs[0].applicant_count == 8."""
        employer = make_employer()
        job_5 = make_job(employer=employer, title="Five Applicants")
        job_2 = make_job(employer=employer, title="Two Applicants")
        job_8 = make_job(employer=employer, title="Eight Applicants")
        for i in range(5):
            make_application(job=job_5, seeker=make_seeker(f"j5_seeker_{i}"))
        for i in range(2):
            make_application(job=job_2, seeker=make_seeker(f"j2_seeker_{i}"))
        for i in range(8):
            make_application(job=job_8, seeker=make_seeker(f"j8_seeker_{i}"))

        stats = get_employer_stats(employer_profile=employer.employer_profile)
        self.assertEqual(stats["top_performing_jobs"][0].pk, job_8.pk)
        self.assertEqual(stats["top_performing_jobs"][0].applicant_count, 8)

    def test_query_count_bounded(self):
        """Same discipline as seeker stats — stable regardless of row count.
        Breakdown (15 total, was 14 pre-M8b-ii):
          1. total_jobs .count()
          2. published_jobs .count()
          3. draft_jobs .count()
          4. pending_approval_jobs .count()
          5. archived_jobs .count()
          6. closed_jobs .count()
          7. suspended_jobs .count() (added M7 Phase 5b — admin-suspended
             is a distinct semantic bucket from voluntary-archived, Rule 12)
          8. total_applications .count()
          9. new_applications_count .count()
          10. shortlisted_count .count()
          11. hired_count .count()
          12. recent_applicants slice (select_related)
          13. daily_apps TruncDate aggregate (NEW in M8b-ii — applications
              timeline chart; annotate + explicit order_by, Rule 3)
          14. upcoming_interviews slice (select_related)
          15. top_performing_jobs annotate + order_by
        Rule 15: the new aggregate fires at position 13, between
        recent_applicants and upcoming_interviews — matching its source
        placement right after recent_applicants=list(...) — verified
        against a real captured query trace, not just source-order guess.
        Constant regardless of the 10 jobs/applicants seeded (not
        O(n))."""
        employer = make_employer()
        for i in range(10):
            job = make_job(employer=employer, title=f"Bounded Emp Job {i}")
            make_application(job=job, seeker=make_seeker(f"bounded_emp_seeker_{i}"))

        with self.assertNumQueries(15):
            get_employer_stats(employer_profile=employer.employer_profile)


class EmployerChartDataTests(TestCase):
    """M8b-ii (FR-051/FR-060): applications-received timeline chart data
    embedded in get_employer_stats' output."""

    def test_timeline_chart_data_in_output(self):
        employer = make_employer()
        stats = get_employer_stats(employer_profile=employer.employer_profile)
        self.assertIn("applications_timeline_chart_data", stats)

    def test_timeline_chart_data_structure_labels_counts_synced(self):
        employer = make_employer()
        job = make_job(employer=employer)
        make_application(job=job, seeker=make_seeker("timeline_seeker"))

        stats = get_employer_stats(employer_profile=employer.employer_profile)
        chart = stats["applications_timeline_chart_data"]
        self.assertIn("labels", chart)
        self.assertIn("counts", chart)
        self.assertEqual(len(chart["labels"]), len(chart["counts"]))

    def test_empty_state_chart_data_empty_lists(self):
        """Rule 16: employer with no applications in the last 30 days ->
        empty labels/counts, not a list of zeros."""
        employer = make_employer()
        stats = get_employer_stats(employer_profile=employer.employer_profile)
        chart = stats["applications_timeline_chart_data"]
        self.assertEqual(chart["labels"], [])
        self.assertEqual(chart["counts"], [])

    def test_only_last_30_days_included(self):
        """An application 60 days old is excluded; one 5 days old is
        included — the daily_apps filter boundary is applied correctly."""
        employer = make_employer()
        job = make_job(employer=employer)
        old = make_application(job=job, seeker=make_seeker("old_app_seeker"))
        Application.objects.filter(pk=old.pk).update(
            applied_at=timezone.now() - timedelta(days=60)
        )
        recent = make_application(job=job, seeker=make_seeker("recent_seeker"))
        Application.objects.filter(pk=recent.pk).update(
            applied_at=timezone.now() - timedelta(days=5)
        )

        stats = get_employer_stats(employer_profile=employer.employer_profile)
        chart = stats["applications_timeline_chart_data"]
        self.assertEqual(len(chart["labels"]), 1)
        self.assertEqual(chart["counts"], [1])

    def test_scoped_to_own_company(self):
        """Rule 9/12: employer A's timeline chart reflects only A's
        applications, never employer B's, even seeded on the same day."""
        employer_a = make_employer("chart_employer_a")
        employer_b = make_employer("chart_employer_b")
        job_a = make_job(employer=employer_a, title="A Job")
        job_b = make_job(employer=employer_b, title="B Job")
        make_application(job=job_a, seeker=make_seeker("chart_seeker_a"))
        for i in range(3):
            seeker_b = make_seeker(f"chart_seeker_b_{i}")
            make_application(job=job_b, seeker=seeker_b)

        profile_a = employer_a.employer_profile
        stats = get_employer_stats(employer_profile=profile_a)
        chart = stats["applications_timeline_chart_data"]
        self.assertEqual(sum(chart["counts"]), 1)


class AdminStatsTests(TestCase):
    def test_empty_state_safe(self):
        """Fresh DB with only 1 admin. All counts sensible."""
        make_admin()
        stats = get_admin_stats()
        self.assertEqual(stats["total_users"], 1)
        self.assertEqual(stats["total_job_seekers"], 0)
        self.assertEqual(stats["total_employers"], 0)
        self.assertEqual(stats["pending_employer_approvals"], [])
        self.assertEqual(stats["pending_job_approvals"], [])
        self.assertEqual(stats["jobs_by_category"], {})

    def test_user_counts_by_role_correct(self):
        """Seed 3 seekers, 2 employers, 1 admin. total=6, job_seekers=3, employers=2."""
        make_admin()
        for i in range(3):
            make_seeker(f"count_seeker_{i}")
        for i in range(2):
            make_employer(f"count_employer_{i}")

        stats = get_admin_stats()
        self.assertEqual(stats["total_users"], 6)
        self.assertEqual(stats["total_job_seekers"], 3)
        self.assertEqual(stats["total_employers"], 2)

    def test_suspended_users_count_uses_is_suspended_field(self):
        """
        M7: is_suspended is the source of truth for admin-suspended
        accounts. M6's is_active=False proxy was retired in M7 Phase 5b
        (see docs/milestones/M7_completion_summary.md, M6 seam swaps).
        Seed via suspend_user() (Rule 10 discipline — fixtures go
        through the real service, not direct flag assignment) so both
        is_suspended and is_active are set exactly as production does.
        """
        admin = make_admin()
        seeker1 = make_seeker("suspended1")
        seeker2 = make_seeker("suspended2")
        suspend_user(user=seeker1, actor=admin, reason="test")
        suspend_user(user=seeker2, actor=admin, reason="test")

        stats = get_admin_stats()
        self.assertEqual(stats["suspended_users_count"], 2)

    def test_pending_approvals_lists_capped_at_10(self):
        """12 unapproved employers seeded; list is capped at 10."""
        for i in range(12):
            make_employer(f"capped_employer_{i}", with_approved_company=False)

        stats = get_admin_stats()
        self.assertEqual(len(stats["pending_employer_approvals"]), 10)

    def test_jobs_by_category_only_published(self):
        """Only published jobs are included in the category breakdown.
        Draft jobs contribute 0 to any category count."""
        employer = make_employer()
        published = make_job(employer=employer, status=Job.Status.PUBLISHED, title="Published")
        make_job(employer=employer, status=Job.Status.DRAFT, title="Draft")

        stats = get_admin_stats()
        self.assertEqual(stats["jobs_by_category"], {published.category.name: 1})

    def test_recent_7d_windows_boundary_correct(self):
        """A job created exactly 6d23h ago is included; exactly 7d1h ago excluded."""
        employer = make_employer()
        inside = make_job(employer=employer, title="Inside Window")
        Job.objects.filter(pk=inside.pk).update(created_at=timezone.now() - timedelta(days=6, hours=23))
        outside = make_job(employer=employer, title="Outside Window")
        Job.objects.filter(pk=outside.pk).update(created_at=timezone.now() - timedelta(days=7, hours=1))

        stats = get_admin_stats()
        self.assertEqual(stats["recent_jobs_7d"], 1)

    def test_query_count_bounded(self):
        """Stable regardless of row count. Breakdown (20 total, observed):
          1. user_agg — 1 aggregate query with 4 conditional Count(filter=Q(...))
          2. suspended_users_count .count()
          3. pending_employer_approvals slice (select_related)
          4. pending_job_approvals slice (select_related)
          5. total_companies .count()
          6. total_jobs .count()
          7. total_published_jobs .count()
          8. total_applications .count()
          9. recent_signups_7d .count()
          10. recent_jobs_7d .count()
          11. recent_applications_7d .count()
          12. jobs_by_category values().annotate().order_by() aggregate
          -- M10 Phase 1 additions below --
          13. user_growth_agg — 1 aggregate with 2 conditional Count(filter=Q(...))
          14. job_growth_agg — 1 aggregate with 2 conditional Count(filter=Q(...))
          15. applications_this_month .count()
          16. recent_signups_24h slice
          17. recent_applications_24h slice (select_related)
          18. recent_audit_entries_24h slice (select_related)
          19. pending_employers_count .count()
          20. pending_jobs_count .count()
        Constant regardless of the 10 employers seeded (not O(n))."""
        make_admin()
        for i in range(10):
            make_employer(f"bounded_admin_employer_{i}", with_approved_company=False)

        with self.assertNumQueries(20):
            get_admin_stats()


class AdminChartDataTests(TestCase):
    """M8b-ii (FR-051/FR-060): jobs-by-category chart data embedded in
    get_admin_stats' output."""

    def test_chart_data_in_output(self):
        stats = get_admin_stats()
        self.assertIn("jobs_by_category_chart_data", stats)

    def test_chart_data_structure(self):
        employer = make_employer()
        make_job(employer=employer, status=Job.Status.PUBLISHED)
        stats = get_admin_stats()
        chart = stats["jobs_by_category_chart_data"]
        self.assertIn("labels", chart)
        self.assertIn("counts", chart)
        self.assertEqual(len(chart["labels"]), len(chart["counts"]))

    def test_empty_state_chart_data_empty_lists(self):
        """Rule 16: no published jobs -> empty labels/counts."""
        stats = get_admin_stats()
        chart = stats["jobs_by_category_chart_data"]
        self.assertEqual(chart["labels"], [])
        self.assertEqual(chart["counts"], [])

    def test_labels_and_counts_synced_with_seeded_categories(self):
        """3 Engineering + 1 Marketing published jobs -> both categories
        present, counts sum to the total published job count."""
        employer = make_employer()
        cat_eng = make_job_category(name="Engineering")
        cat_mkt = make_job_category(name="Marketing")
        for i in range(3):
            make_job(
                employer=employer, status=Job.Status.PUBLISHED,
                category=cat_eng, title=f"Eng {i}",
            )
        make_job(
            employer=employer, status=Job.Status.PUBLISHED,
            category=cat_mkt, title="Mkt",
        )

        stats = get_admin_stats()
        chart = stats["jobs_by_category_chart_data"]
        self.assertIn("Engineering", chart["labels"])
        self.assertIn("Marketing", chart["labels"])
        self.assertEqual(sum(chart["counts"]), 4)

    def test_order_by_count_descending_preserved(self):
        """Rule 3: labels/counts stay ordered by count descending,
        inherited from get_admin_stats' existing jobs_by_category dict."""
        employer = make_employer()
        cat_small = make_job_category(name="Small")
        cat_big = make_job_category(name="Big")
        make_job(
            employer=employer, status=Job.Status.PUBLISHED,
            category=cat_small, title="Small Job",
        )
        for i in range(5):
            make_job(
                employer=employer, status=Job.Status.PUBLISHED,
                category=cat_big, title=f"Big Job {i}",
            )

        stats = get_admin_stats()
        chart = stats["jobs_by_category_chart_data"]
        self.assertEqual(chart["labels"][0], "Big")
        self.assertEqual(chart["counts"][0], 5)
        self.assertEqual(chart["labels"][1], "Small")
        self.assertEqual(chart["counts"][1], 1)
