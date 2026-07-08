from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import Education, Experience, Resume, User
from accounts.services import recalculate_profile_completion
from core.models import Skill


class ProfileAccessTests(TestCase):
    def setUp(self):
        self.job_seeker = User.objects.create_user(
            username="seeker1", email="seeker1@example.com", password="Pass1234!", role=User.Role.JOB_SEEKER
        )
        self.employer = User.objects.create_user(
            username="employer1", email="employer1@example.com", password="Pass1234!", role=User.Role.EMPLOYER
        )

    def test_employer_cannot_access_job_seeker_profile_page(self):
        self.client.login(username="employer1", password="Pass1234!")
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 403)  # wrong role, but authenticated

    def test_job_seeker_can_access_profile_page(self):
        self.client.login(username="seeker1", password="Pass1234!")
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)


class EducationCrudTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="seeker2", email="seeker2@example.com", password="Pass1234!", role=User.Role.JOB_SEEKER
        )
        self.other_user = User.objects.create_user(
            username="seeker3", email="seeker3@example.com", password="Pass1234!", role=User.Role.JOB_SEEKER
        )
        self.client.login(username="seeker2", password="Pass1234!")

    def test_add_education(self):
        response = self.client.post(
            reverse("accounts:education_add"),
            {
                "institution": "Test University",
                "degree": "BSc Computer Science",
                "field_of_study": "Cybersecurity",
                "start_date": "2020-01-01",
                "currently_studying": "on",
            },
        )
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertEqual(Education.objects.filter(profile__user=self.user).count(), 1)

    def test_missing_end_date_without_currently_studying_is_invalid(self):
        response = self.client.post(
            reverse("accounts:education_add"),
            {
                "institution": "Test University",
                "degree": "BSc",
                "field_of_study": "CS",
                "start_date": "2020-01-01",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Education.objects.exists())

    def test_cannot_edit_another_users_education(self):
        other_education = Education.objects.create(
            profile=self.other_user.job_seeker_profile,
            institution="Other Uni",
            degree="BA",
            start_date=date(2019, 1, 1),
            currently_studying=True,
        )
        response = self.client.get(reverse("accounts:education_edit", args=[other_education.pk]))
        self.assertEqual(response.status_code, 404)


class ResumeUploadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="seeker4", email="seeker4@example.com", password="Pass1234!", role=User.Role.JOB_SEEKER
        )
        self.client.login(username="seeker4", password="Pass1234!")

    def test_upload_resume_marks_it_active_and_previous_inactive(self):
        first = SimpleUploadedFile("resume1.pdf", b"%PDF-1.4 fake", content_type="application/pdf")
        self.client.post(reverse("accounts:resume_upload"), {"file": first})
        second = SimpleUploadedFile("resume2.pdf", b"%PDF-1.4 fake2", content_type="application/pdf")
        self.client.post(reverse("accounts:resume_upload"), {"file": second})

        resumes = Resume.objects.filter(profile__user=self.user).order_by("uploaded_at")
        self.assertEqual(resumes.count(), 2)
        self.assertFalse(resumes.first().is_active)
        self.assertTrue(resumes.last().is_active)

    def test_non_pdf_resume_rejected(self):
        bad_file = SimpleUploadedFile("resume.txt", b"not a pdf", content_type="text/plain")
        response = self.client.post(reverse("accounts:resume_upload"), {"file": bad_file})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Resume.objects.exists())


class ProfileCompletionTests(TestCase):
    def test_completion_increases_as_fields_are_filled(self):
        user = User.objects.create_user(
            username="seeker5", email="seeker5@example.com", password="Pass1234!", role=User.Role.JOB_SEEKER
        )
        profile = user.job_seeker_profile
        self.assertEqual(recalculate_profile_completion(profile), 0)

        profile.bio = "Hello"
        profile.save()
        skill = Skill.objects.create(name="Python")
        profile.skills.add(skill)
        Experience.objects.create(
            profile=profile,
            company_name="Acme",
            job_title="Dev",
            start_date=date(2021, 1, 1),
            currently_working=True,
        )

        percentage = recalculate_profile_completion(profile)
        self.assertGreater(percentage, 0)
        self.assertLess(percentage, 100)
