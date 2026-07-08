from django.test import TestCase
from django.urls import reverse

from accounts.models import Resume
from applications.tests.factories import make_admin, make_application, make_employer, make_job, make_seeker

VALID_PDF_BYTES = b"%PDF-1.4\n%test content"


class ResumeDownloadViewTests(TestCase):
    def setUp(self):
        self.seeker = make_seeker("resume_dl_seeker", with_active_resume=False)
        self.resume = Resume.objects.create(
            profile=self.seeker.job_seeker_profile,
            file="resumes/nonexistent-file-for-tests.pdf",
        )

    def _write_real_file(self):
        """Replace the resume's file with one that actually exists on disk,
        for tests that need a genuinely-servable file."""
        from django.core.files.base import ContentFile

        self.resume.file.save("resume_dl.pdf", ContentFile(VALID_PDF_BYTES), save=True)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_owner_can_download(self):
        self._write_real_file()
        self.client.login(username="resume_dl_seeker", password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_other_seeker_cannot_download(self):
        """Rule 9: authorization failure is 404, not 403."""
        self._write_real_file()
        other = make_seeker("resume_dl_other_seeker", with_active_resume=False)
        self.client.login(username=other.username, password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 404)

    def test_employer_with_application_can_download(self):
        self._write_real_file()
        employer = make_employer("resume_dl_employer_a")
        job = make_job(employer=employer)
        make_application(job=job, seeker=self.seeker, resume=self.resume)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 200)

    def test_employer_without_application_cannot_download(self):
        """Rule 9: authorization failure is 404, not 403."""
        self._write_real_file()
        employer = make_employer("resume_dl_employer_b")
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 404)

    def test_employer_without_company_cannot_download(self):
        """Rule 13 gap closure: the no-company branch of _employer_has_application()."""
        self._write_real_file()
        employer = make_employer("resume_dl_employer_no_company", with_approved_company=False)
        self.client.login(username=employer.username, password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 404)

    def test_admin_can_download(self):
        self._write_real_file()
        admin = make_admin("resume_dl_admin")
        self.client.login(username=admin.username, password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 200)

    def test_missing_file_on_disk_returns_404(self):
        """The DB record exists but no real file backs it (setUp's default)."""
        self.client.login(username="resume_dl_seeker", password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 404)

    def test_nonexistent_resume_pk_returns_404(self):
        self.client.login(username="resume_dl_seeker", password="Pass1234!")
        response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": 999999}))
        self.assertEqual(response.status_code, 404)

    def test_query_count_bounded_for_owner(self):
        """
        Rule 6: bound derived from a real captured trace (assertNumQueries
        deliberately set wrong once to force the full trace, then read):
          1. session lookup
          2. user lookup (AuthenticationMiddleware)
          3. Resume lookup (get_object_or_404)
          4. JobSeekerProfile lookup (resume.profile, lazy FK load)
          5. User lookup (resume.profile.user, for the download filename)
          6-8. session-save SAVEPOINT/UPDATE/RELEASE trio
               (SESSION_SAVE_EVERY_REQUEST=True)
        A fixed cost per single download, not proportional to any list —
        no N+1 pattern here.
        """
        self._write_real_file()
        self.client.login(username="resume_dl_seeker", password="Pass1234!")
        with self.assertNumQueries(8):
            response = self.client.get(reverse("accounts:resume_download", kwargs={"pk": self.resume.pk}))
        self.assertEqual(response.status_code, 200)


class ProfilePhotoViewTests(TestCase):
    def setUp(self):
        self.seeker = make_seeker("photo_dl_seeker", with_active_resume=False)

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(
            reverse("accounts:profile_photo", kwargs={"user_id": self.seeker.pk})
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_authenticated_user_can_view_any_photo(self):
        from django.core.files.base import ContentFile

        profile = self.seeker.job_seeker_profile
        profile.photo.save("photo.jpg", ContentFile(b"\xff\xd8\xff\xe0fakejpeg"), save=True)

        other = make_seeker("photo_dl_viewer", with_active_resume=False)
        self.client.login(username=other.username, password="Pass1234!")
        response = self.client.get(
            reverse("accounts:profile_photo", kwargs={"user_id": self.seeker.pk})
        )
        self.assertEqual(response.status_code, 200)

    def test_nonexistent_user_returns_404(self):
        self.client.login(username="photo_dl_seeker", password="Pass1234!")
        response = self.client.get(reverse("accounts:profile_photo", kwargs={"user_id": 999999}))
        self.assertEqual(response.status_code, 404)

    def test_missing_photo_returns_404(self):
        """seeker has a job_seeker_profile but no photo uploaded."""
        self.client.login(username="photo_dl_seeker", password="Pass1234!")
        response = self.client.get(
            reverse("accounts:profile_photo", kwargs={"user_id": self.seeker.pk})
        )
        self.assertEqual(response.status_code, 404)

    def test_employer_target_returns_404(self):
        """A user_id belonging to an employer (no job_seeker_profile) is a 404."""
        employer = make_employer("photo_dl_employer")
        self.client.login(username="photo_dl_seeker", password="Pass1234!")
        response = self.client.get(
            reverse("accounts:profile_photo", kwargs={"user_id": employer.pk})
        )
        self.assertEqual(response.status_code, 404)
