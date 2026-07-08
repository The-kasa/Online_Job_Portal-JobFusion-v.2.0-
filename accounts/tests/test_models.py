from datetime import date

from django.test import TestCase

from accounts.models import (
    Certificate,
    Education,
    EmployerProfile,
    Experience,
    JobSeekerProfile,
    Resume,
    User,
)


class UserSignalTests(TestCase):
    def test_creating_job_seeker_user_creates_profile(self):
        user = User.objects.create_user(
            username="jseeker", email="js@example.com", password="pass12345", role=User.Role.JOB_SEEKER
        )
        self.assertTrue(JobSeekerProfile.objects.filter(user=user).exists())
        self.assertFalse(EmployerProfile.objects.filter(user=user).exists())

    def test_creating_employer_user_creates_profile(self):
        user = User.objects.create_user(
            username="employer1", email="emp@example.com", password="pass12345", role=User.Role.EMPLOYER
        )
        self.assertTrue(EmployerProfile.objects.filter(user=user).exists())
        self.assertFalse(JobSeekerProfile.objects.filter(user=user).exists())

    def test_creating_admin_user_creates_no_role_profile(self):
        user = User.objects.create_user(
            username="admin1", email="admin1@example.com", password="pass12345", role=User.Role.ADMIN
        )
        self.assertFalse(JobSeekerProfile.objects.filter(user=user).exists())
        self.assertFalse(EmployerProfile.objects.filter(user=user).exists())


class StrTests(TestCase):
    """Rule 13 gap closure: __str__ methods across every accounts model."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="strtestuser",
            email="strtest@example.com",
            password="pass12345",
            role=User.Role.JOB_SEEKER,
            first_name="Ada",
            last_name="Lovelace",
        )

    def test_user_str_uses_full_name_when_present(self):
        self.assertEqual(str(self.user), "Ada Lovelace")

    def test_user_str_falls_back_to_username_without_full_name(self):
        user = User.objects.create_user(
            username="noname", email="noname@example.com", password="pass12345", role=User.Role.JOB_SEEKER
        )
        self.assertEqual(str(user), "noname")

    def test_job_seeker_profile_str(self):
        profile = self.user.job_seeker_profile
        self.assertEqual(str(profile), f"Job Seeker: {self.user}")

    def test_employer_profile_str(self):
        employer = User.objects.create_user(
            username="strtestemployer",
            email="strtestemployer@example.com",
            password="pass12345",
            role=User.Role.EMPLOYER,
        )
        self.assertEqual(str(employer.employer_profile), f"Employer: {employer}")

    def test_education_str(self):
        education = Education.objects.create(
            profile=self.user.job_seeker_profile,
            institution="MIT",
            degree="BSc Computer Science",
            start_date=date(2015, 1, 1),
            currently_studying=True,
        )
        self.assertEqual(str(education), "BSc Computer Science @ MIT")

    def test_experience_str(self):
        experience = Experience.objects.create(
            profile=self.user.job_seeker_profile,
            company_name="Acme Corp",
            job_title="Software Engineer",
            start_date=date(2020, 1, 1),
            currently_working=True,
        )
        self.assertEqual(str(experience), "Software Engineer @ Acme Corp")

    def test_certificate_str(self):
        certificate = Certificate.objects.create(
            profile=self.user.job_seeker_profile,
            title="AWS Certified",
            issuer="Amazon",
            issue_date=date(2022, 1, 1),
        )
        self.assertEqual(str(certificate), "AWS Certified")

    def test_resume_str(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        resume = Resume.objects.create(
            profile=self.user.job_seeker_profile,
            file=SimpleUploadedFile("resume.pdf", b"content"),
        )
        expected = f"Resume for {self.user} ({resume.uploaded_at:%Y-%m-%d})"
        self.assertEqual(str(resume), expected)
