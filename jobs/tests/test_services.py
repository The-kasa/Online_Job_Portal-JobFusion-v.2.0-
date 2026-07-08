from django.test import TestCase

from applications.tests.factories import make_application, make_employer, make_job, make_seeker
from jobs.services import get_applicant_count


class GetApplicantCountTests(TestCase):
    """Rule 13 gap closure: get_applicant_count()."""

    def test_zero_when_no_applications(self):
        job = make_job()
        self.assertEqual(get_applicant_count(job=job), 0)

    def test_counts_applications_for_the_given_job(self):
        job = make_job()
        make_application(job=job, seeker=make_seeker("applicant_count_seeker_a"))
        make_application(job=job, seeker=make_seeker("applicant_count_seeker_b"))
        self.assertEqual(get_applicant_count(job=job), 2)

    def test_does_not_count_other_jobs_applications(self):
        job = make_job(employer=make_employer("applicant_count_emp_a"))
        other_job = make_job(employer=make_employer("applicant_count_emp_b"))
        make_application(job=other_job)
        self.assertEqual(get_applicant_count(job=job), 0)
