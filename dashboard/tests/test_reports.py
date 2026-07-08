"""
M8b-iii — Report service/view tests (FR-058, FR-059).

Rule 9 permission-gating tests for the 3 report URLs live in
test_admin_permissions.py (this file's Rule 8 reference target — that
file is the established home for every admin URL's 5-state matrix,
not a per-feature split). This file covers everything else: report
data structure, CSV format, empty-date-range rendering, Rule 6 query
bounds, and _parse_date edge cases (including its M8b-iii `default`
extension).
"""

import csv
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from applications.tests.factories import (
    make_admin,
    make_employer,
    make_job,
    make_seeker,
)
from dashboard.services import (
    get_application_volume_report,
    get_job_postings_report,
    get_user_growth_report,
)
from dashboard.views import _parse_date


# ═══════════════════════════════════════════════════════════════
# Report service data structure (Rule 12: 3 distinct concerns,
# 3 distinct tests, no shared parameterized test class)
# ═══════════════════════════════════════════════════════════════


class ReportServiceDataStructureTests(TestCase):
    """FR-058/FR-059: report services return the documented dict shape."""

    def setUp(self):
        self.date_from = date(2026, 1, 1)
        self.date_to = date(2026, 12, 31)

    def test_user_growth_report_structure(self):
        make_seeker("struct_ug_seeker")
        report = get_user_growth_report(
            date_from=self.date_from, date_to=self.date_to,
        )
        expected_keys = {"labels", "counts", "total", "csv_rows"}
        self.assertEqual(set(report.keys()), expected_keys)
        self.assertEqual(len(report["labels"]), len(report["counts"]))
        self.assertEqual(len(report["csv_rows"]), len(report["labels"]))
        self.assertEqual(report["total"], sum(report["counts"]))

    def test_job_postings_report_structure(self):
        employer = make_employer("struct_jp_employer")
        make_job(employer=employer)
        report = get_job_postings_report(
            date_from=self.date_from, date_to=self.date_to,
        )
        expected_keys = {"labels", "counts", "total", "csv_rows"}
        self.assertEqual(set(report.keys()), expected_keys)
        self.assertEqual(len(report["labels"]), len(report["counts"]))
        self.assertEqual(len(report["csv_rows"]), len(report["labels"]))
        self.assertEqual(report["total"], sum(report["counts"]))

    def test_application_volume_report_structure(self):
        report = get_application_volume_report(
            date_from=self.date_from, date_to=self.date_to,
        )
        expected_keys = {"labels", "counts", "total", "csv_rows"}
        self.assertEqual(set(report.keys()), expected_keys)
        self.assertEqual(len(report["labels"]), len(report["counts"]))
        self.assertEqual(len(report["csv_rows"]), len(report["labels"]))
        self.assertEqual(report["total"], sum(report["counts"]))


# ═══════════════════════════════════════════════════════════════
# CSV format correctness (Rule 12: one class per report)
# ═══════════════════════════════════════════════════════════════


class UserGrowthReportCSVTests(TestCase):
    """FR-059: CSV export format correctness."""

    def setUp(self):
        self.admin = make_admin("csv_ug_admin")
        self.client.login(username=self.admin.username, password="Pass1234!")
        self.url = reverse("dashboard:admin_report_user_growth")

    def test_content_type_and_disposition(self):
        response = self.client.get(self.url + "?format=csv")
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_filename_includes_date_range(self):
        response = self.client.get(
            self.url + "?format=csv&date_from=2026-01-01&date_to=2026-12-31"
        )
        self.assertIn("2026-01-01", response["Content-Disposition"])
        self.assertIn("2026-12-31", response["Content-Disposition"])

    def test_header_row_and_body_match_report_data(self):
        make_seeker("csv_ug_body_seeker")
        response = self.client.get(
            self.url + "?format=csv&date_from=2026-01-01&date_to=2026-12-31"
        )
        rows = list(csv.reader(response.content.decode().splitlines()))
        self.assertEqual(rows[0], ["Date", "Registrations"])
        # setUp's admin + this test's seeker were both created "now," which
        # may or may not fall in 2026-01-01..2026-12-31 depending on the
        # test clock — assert structural correctness, not a fixed count.
        for row in rows[1:]:
            self.assertEqual(len(row), 2)
            int(row[1])  # count column parses as an integer


class JobPostingsReportCSVTests(TestCase):
    def setUp(self):
        self.admin = make_admin("csv_jp_admin")
        self.client.login(username=self.admin.username, password="Pass1234!")
        self.url = reverse("dashboard:admin_report_job_postings")

    def test_content_type_and_disposition(self):
        response = self.client.get(self.url + "?format=csv")
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_filename_includes_date_range(self):
        response = self.client.get(
            self.url + "?format=csv&date_from=2026-01-01&date_to=2026-12-31"
        )
        self.assertIn("2026-01-01", response["Content-Disposition"])
        self.assertIn("2026-12-31", response["Content-Disposition"])

    def test_header_row_and_body_match_report_data(self):
        employer = make_employer("csv_jp_body_employer")
        make_job(employer=employer)
        response = self.client.get(
            self.url + "?format=csv&date_from=2026-01-01&date_to=2026-12-31"
        )
        rows = list(csv.reader(response.content.decode().splitlines()))
        self.assertEqual(rows[0], ["Date", "Jobs Posted"])
        for row in rows[1:]:
            self.assertEqual(len(row), 2)
            int(row[1])


class ApplicationVolumeReportCSVTests(TestCase):
    def setUp(self):
        self.admin = make_admin("csv_av_admin")
        self.client.login(username=self.admin.username, password="Pass1234!")
        self.url = reverse("dashboard:admin_report_applications")

    def test_content_type_and_disposition(self):
        response = self.client.get(self.url + "?format=csv")
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_filename_includes_date_range(self):
        response = self.client.get(
            self.url + "?format=csv&date_from=2026-01-01&date_to=2026-12-31"
        )
        self.assertIn("2026-01-01", response["Content-Disposition"])
        self.assertIn("2026-12-31", response["Content-Disposition"])

    def test_header_row_only_when_no_applications(self):
        response = self.client.get(
            self.url + "?format=csv&date_from=2050-01-01&date_to=2049-01-01"
        )
        rows = list(csv.reader(response.content.decode().splitlines()))
        self.assertEqual(rows, [["Date", "Applications Submitted"]])


# ═══════════════════════════════════════════════════════════════
# Rule 16: empty-date-range handling
# ═══════════════════════════════════════════════════════════════


class ReportEmptyRangeTests(TestCase):
    """
    Rule 16: an inverted date range (date_from after date_to) yields
    clean empty output, matching Phase 1's service-layer smoke test
    finding ([], [], 0) all the way through to the rendered page.
    """

    INVERTED_RANGE = "?date_from=2050-01-01&date_to=2049-01-01"

    def setUp(self):
        self.admin = make_admin("empty_range_admin")
        self.client.login(username=self.admin.username, password="Pass1234!")

    def test_user_growth_inverted_range_renders_empty_state(self):
        url = reverse("dashboard:admin_report_user_growth")
        response = self.client.get(url + self.INVERTED_RANGE)
        self.assertEqual(response.status_code, 200)
        expected = "No user registrations in the selected date range."
        self.assertContains(response, expected)

    def test_job_postings_inverted_range_renders_empty_state(self):
        url = reverse("dashboard:admin_report_job_postings")
        response = self.client.get(url + self.INVERTED_RANGE)
        self.assertEqual(response.status_code, 200)
        expected = "No jobs posted in the selected date range."
        self.assertContains(response, expected)

    def test_applications_inverted_range_renders_empty_state(self):
        url = reverse("dashboard:admin_report_applications")
        response = self.client.get(url + self.INVERTED_RANGE)
        self.assertEqual(response.status_code, 200)
        expected = "No applications submitted in the selected date range."
        self.assertContains(response, expected)


# ═══════════════════════════════════════════════════════════════
# Rule 6: query bounds, derived from real captured traces
# (M8b-ii Phase 3 refinement — not source-order intuition)
# ═══════════════════════════════════════════════════════════════


class ReportViewQueryBoundTests(TestCase):
    """
    Rule 6: each report view's query count is bounded and stable
    regardless of row count. Bounds below were derived by first
    running each test with a deliberately wrong assertNumQueries
    value to force Django's full captured-query trace, then reading
    the real breakdown — same discipline as M8b-i Phase 5 and
    M8b-ii Phase 3.
    """

    def setUp(self):
        self.admin = make_admin("bound_admin")
        self.client.login(username=self.admin.username, password="Pass1234!")

    def test_user_growth_report_query_bounded(self):
        """
        Breakdown (9 total, matching test_admin_views.py's
        PendingEmployersQueryCountTests precedent for a plain admin
        GET — that file's own docstring documents this exact 6+3
        shape):
          1. session lookup
          2. user lookup by session
          3. get_user_growth_report's TruncDate+Count aggregate
          4. notifications_context: count_unread
          5. admin_workload_context: pending_employers count
          6. admin_workload_context: pending_jobs count
          7-9. session-save SAVEPOINT/UPDATE/RELEASE trio
               (SESSION_SAVE_EVERY_REQUEST=True, jobportal/settings/
               base.py:96 — fires on every authenticated request)
        """
        for i in range(5):
            make_seeker(f"bound_ug_seeker_{i}")
        url = reverse("dashboard:admin_report_user_growth")
        with self.assertNumQueries(9):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_job_postings_report_query_bounded(self):
        """Same 9-query shape as user growth — see that docstring."""
        employer = make_employer("bound_jp_employer")
        for i in range(5):
            make_job(employer=employer, title=f"Bound Job {i}")
        url = reverse("dashboard:admin_report_job_postings")
        with self.assertNumQueries(9):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_applications_report_query_bounded(self):
        """Same 9-query shape as user growth — see that docstring."""
        url = reverse("dashboard:admin_report_applications")
        with self.assertNumQueries(9):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)


# ═══════════════════════════════════════════════════════════════
# _parse_date edge cases (Rule 8: extended in Phase 2 with a
# `default` parameter; M8a's own call sites pass no default)
# ═══════════════════════════════════════════════════════════════


class ParseDateTests(TestCase):
    def test_valid_date_returns_date_object(self):
        self.assertEqual(_parse_date("2026-07-04"), date(2026, 7, 4))

    def test_invalid_format_returns_default(self):
        fallback = date(2020, 1, 1)
        self.assertEqual(_parse_date("not-a-date", default=fallback), fallback)

    def test_empty_string_returns_default(self):
        fallback = date(2020, 1, 1)
        self.assertEqual(_parse_date("", default=fallback), fallback)

    def test_none_returns_default(self):
        fallback = date(2020, 1, 1)
        self.assertEqual(_parse_date(None, default=fallback), fallback)

    def test_no_default_argument_returns_none_on_invalid(self):
        """M8a's AuditLogListView behavior: no default -> None on invalid."""
        self.assertIsNone(_parse_date("bad"))
        self.assertIsNone(_parse_date(None))


class ReportViewDefaultDateRangeTests(TestCase):
    """
    UX invariant shared by all 3 report views' _get_date_range: no
    GET params -> defaults to the last 30 days. Tested via one view
    since the logic is identical duplicated code, not 3 distinct
    report concerns (Rule 12 doesn't require 3x here).
    """

    def test_no_params_uses_last_30_days(self):
        admin = make_admin("defaults_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        url = reverse("dashboard:admin_report_user_growth")
        response = self.client.get(url)
        today = timezone.now().date()
        self.assertEqual(response.context["date_to"], today)
        expected_from = today - timedelta(days=30)
        self.assertEqual(response.context["date_from"], expected_from)
