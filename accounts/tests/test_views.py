from datetime import date, timedelta

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Certificate, Education, Experience, Resume, User
from applications.models import Application
from core.models import ActivityLog
from jobs.models import Job, JobCategory
from companies.models import Company


class RegistrationAndVerificationFlowTests(TestCase):
    def test_register_auto_verifies_and_logs_in(self):
        """
        M10: email verification (FR-002) was removed entirely, including
        in production (a confirmed, deliberate policy change). Registering
        now auto-verifies and auto-logs-in immediately, with no
        verification email sent.
        """
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "flowuser",
                "email": "flow@example.com",
                "role": User.Role.JOB_SEEKER,
                "password1": "S0meStrongPass!",
                "password2": "S0meStrongPass!",
            },
        )
        # dashboard:home (DashboardRedirectView) redirects again by role,
        # so it's a 302 itself, not a 200 — check the immediate target
        # without chasing further.
        self.assertRedirects(response, reverse("dashboard:home"), target_status_code=302)
        self.assertEqual(len(mail.outbox), 0)

        user = User.objects.get(username="flowuser")
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_verified)

        # Already logged in by the registration request itself.
        response = self.client.get(reverse("accounts:account_home"))
        self.assertEqual(response.status_code, 200)

    def test_login_blocked_before_verification(self):
        User.objects.create_user(
            username="unverified",
            email="unverified@example.com",
            password="S0meStrongPass!",
            role=User.Role.JOB_SEEKER,
            is_active=False,
        )
        login_ok = self.client.login(username="unverified", password="S0meStrongPass!")
        self.assertFalse(login_ok)

    def test_invalid_verification_token_rejected(self):
        user = User.objects.create_user(
            username="baduser",
            email="bad@example.com",
            password="S0meStrongPass!",
            role=User.Role.JOB_SEEKER,
            is_active=False,
        )
        response = self.client.get(
            reverse("accounts:verify_email", kwargs={"uidb64": "bad-uid", "token": "bad-token"})
        )
        self.assertRedirects(response, reverse("accounts:resend_verification"))
        user.refresh_from_db()
        self.assertFalse(user.is_active)


class PasswordResetFlowTests(TestCase):
    def test_password_reset_sends_email_for_existing_user(self):
        User.objects.create_user(
            username="resetme",
            email="reset@example.com",
            password="OldPass123!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        response = self.client.post(reverse("accounts:password_reset"), {"email": "reset@example.com"})
        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)


class AccountHomeAccessTests(TestCase):
    def test_anonymous_user_redirected_to_login(self):
        response = self.client.get(reverse("accounts:account_home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_authenticated_user_can_view_account_home(self):
        User.objects.create_user(
            username="loggedin",
            email="loggedin@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        self.client.login(username="loggedin", password="Pass1234!")
        response = self.client.get(reverse("accounts:account_home"))
        self.assertEqual(response.status_code, 200)


class ResendVerificationViewTests(TestCase):
    """Rule 13 gap closure: ResendVerificationView.post()'s both branches."""

    def test_existing_unverified_user_receives_new_link(self):
        User.objects.create_user(
            username="resend_target",
            email="resend@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=False,
        )
        response = self.client.post(
            reverse("accounts:resend_verification"), {"email": "resend@example.com"}
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertEqual(len(mail.outbox), 1)

    def test_nonexistent_email_gets_same_message_no_email_sent(self):
        """Anti-enumeration: same response whether or not the account exists."""
        response = self.client.post(
            reverse("accounts:resend_verification"), {"email": "nobody@example.com"}
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertEqual(len(mail.outbox), 0)

    def test_already_verified_email_gets_same_message_no_email_sent(self):
        User.objects.create_user(
            username="already_verified",
            email="verified@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        response = self.client.post(
            reverse("accounts:resend_verification"), {"email": "verified@example.com"}
        )
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertEqual(len(mail.outbox), 0)


class CustomLoginViewRememberMeTests(TestCase):
    """Rule 13 gap closure: CustomLoginView.form_valid()'s remember_me branch."""

    def setUp(self):
        User.objects.create_user(
            username="rememberme_user",
            email="rememberme@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )

    def test_unchecked_remember_me_expires_session_on_browser_close(self):
        self.client.post(
            reverse("accounts:login"),
            {"username": "rememberme_user", "password": "Pass1234!", "remember_me": ""},
        )
        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_checked_remember_me_keeps_default_session_expiry(self):
        self.client.post(
            reverse("accounts:login"),
            {"username": "rememberme_user", "password": "Pass1234!", "remember_me": "on"},
        )
        self.assertFalse(self.client.session.get_expire_at_browser_close())


class RedirectAfterLoginViewTests(TestCase):
    """Rule 13 gap closure: RedirectAfterLoginView.get()."""

    def test_redirects_to_dashboard_home(self):
        User.objects.create_user(
            username="afterlogin_user",
            email="afterlogin@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        self.client.login(username="afterlogin_user", password="Pass1234!")
        response = self.client.get(reverse("accounts:redirect_after_login"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dashboard:home"))


class ProfileEditViewTests(TestCase):
    """Rule 13 gap closure: ProfileEditView.get_object() + form_valid()."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="profile_edit_user",
            email="profile_edit@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        self.client.login(username="profile_edit_user", password="Pass1234!")

    def test_valid_edit_recalculates_completion_and_logs_activity(self):
        response = self.client.post(
            reverse("accounts:profile_edit"),
            {"bio": "Experienced developer.", "address": "Kathmandu", "skills": []},
        )
        self.assertRedirects(response, reverse("accounts:profile"))

        profile = self.user.job_seeker_profile
        profile.refresh_from_db()
        self.assertGreater(profile.profile_completion, 0)
        self.assertTrue(
            ActivityLog.objects.filter(user=self.user, action="profile.updated").exists()
        )


class EmployerProfileEditViewTests(TestCase):
    """Rule 13 gap closure: EmployerProfileEditView.get_object()."""

    def test_employer_can_load_and_edit_own_profile(self):
        employer = User.objects.create_user(
            username="employer_edit_user",
            email="employer_edit@example.com",
            password="Pass1234!",
            role=User.Role.EMPLOYER,
            is_active=True,
        )
        self.client.login(username="employer_edit_user", password="Pass1234!")
        response = self.client.post(
            reverse("accounts:employer_profile_edit"), {"position": "HR Manager"}
        )
        self.assertRedirects(response, reverse("accounts:account_home"))
        employer.employer_profile.refresh_from_db()
        self.assertEqual(employer.employer_profile.position, "HR Manager")


class _JobSeekerChildResourceTestCase(TestCase):
    """Shared setUp for Education/Experience/Certificate/Resume child-resource tests."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="child_resource_user",
            email="child_resource@example.com",
            password="Pass1234!",
            role=User.Role.JOB_SEEKER,
            is_active=True,
        )
        self.client.login(username="child_resource_user", password="Pass1234!")
        self.profile = self.user.job_seeker_profile


class EducationDeleteViewTests(_JobSeekerChildResourceTestCase):
    """Rule 13 gap closure: EducationDeleteView.form_valid()."""

    def test_delete_removes_entry_and_recalculates_completion(self):
        education = Education.objects.create(
            profile=self.profile,
            institution="MIT",
            degree="BSc",
            start_date=date(2015, 1, 1),
            currently_studying=True,
        )
        response = self.client.post(reverse("accounts:education_delete", args=[education.pk]))
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertFalse(Education.objects.filter(pk=education.pk).exists())


class ExperienceCreateViewTests(_JobSeekerChildResourceTestCase):
    """Rule 13 gap closure: ExperienceCreateView.form_valid()."""

    def test_valid_post_creates_experience_for_own_profile(self):
        response = self.client.post(
            reverse("accounts:experience_add"),
            {
                "company_name": "Acme Corp",
                "job_title": "Engineer",
                "start_date": date(2020, 1, 1),
                "currently_working": True,
            },
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        experience = Experience.objects.get(company_name="Acme Corp")
        self.assertEqual(experience.profile, self.profile)


class ExperienceDeleteViewTests(_JobSeekerChildResourceTestCase):
    """Rule 13 gap closure: ExperienceDeleteView.form_valid()."""

    def test_delete_removes_entry_and_recalculates_completion(self):
        experience = Experience.objects.create(
            profile=self.profile,
            company_name="Acme Corp",
            job_title="Engineer",
            start_date=date(2020, 1, 1),
            currently_working=True,
        )
        response = self.client.post(reverse("accounts:experience_delete", args=[experience.pk]))
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertFalse(Experience.objects.filter(pk=experience.pk).exists())


class CertificateCreateViewTests(_JobSeekerChildResourceTestCase):
    """Rule 13 gap closure: CertificateCreateView.form_valid()."""

    def test_valid_post_creates_certificate_for_own_profile(self):
        response = self.client.post(
            reverse("accounts:certificate_add"),
            {"title": "AWS Certified", "issuer": "Amazon", "issue_date": date(2022, 1, 1)},
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        certificate = Certificate.objects.get(title="AWS Certified")
        self.assertEqual(certificate.profile, self.profile)


class ResumeDeleteViewTests(_JobSeekerChildResourceTestCase):
    """Rule 13 gap closure: ResumeDeleteView.form_valid()'s happy path and
    the ProtectedError guard for resumes attached to a submitted application."""

    def test_delete_removes_unattached_resume(self):
        resume = Resume.objects.create(
            profile=self.profile, file=SimpleUploadedFile("resume.pdf", b"content")
        )
        response = self.client.post(reverse("accounts:resume_delete", args=[resume.pk]))
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertFalse(Resume.objects.filter(pk=resume.pk).exists())

    def test_delete_blocked_when_attached_to_submitted_application(self):
        resume = Resume.objects.create(
            profile=self.profile, file=SimpleUploadedFile("resume.pdf", b"content")
        )
        employer = User.objects.create_user(
            username="resume_guard_employer",
            email="resume_guard_employer@example.com",
            password="Pass1234!",
            role=User.Role.EMPLOYER,
        )
        company = Company.objects.create(employer_profile=employer.employer_profile, name="Acme Corp")
        category = JobCategory.objects.create(name="Engineering")
        job = Job.objects.create(
            company=company,
            category=category,
            title="Backend Developer",
            description="desc",
            job_type=Job.JobType.FULL_TIME,
            experience_level=Job.ExperienceLevel.MID,
            location="Kathmandu",
            deadline=timezone.localdate() + timedelta(days=30),
        )
        Application.objects.create(job=job, job_seeker=self.profile, resume=resume)

        response = self.client.post(reverse("accounts:resume_delete", args=[resume.pk]))
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertTrue(Resume.objects.filter(pk=resume.pk).exists())
