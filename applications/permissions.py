from django.contrib.auth.mixins import UserPassesTestMixin

from accounts.permissions import EmployerRequiredMixin, JobSeekerRequiredMixin


class IsApplicationOwnerMixin(JobSeekerRequiredMixin, UserPassesTestMixin):
    """Only the applying job seeker can access their own application (NFR-SEC-05).

    Assumes the view has a get_object() returning an Application instance.
    """

    def test_func(self):
        if not super().test_func():
            return False
        application = self._get_application()
        return application.job_seeker.user_id == self.request.user.id

    def _get_application(self):
        return self.get_object()


class IsApplicationJobOwnerMixin(EmployerRequiredMixin, UserPassesTestMixin):
    """Only the employer who owns the job (via company) can view/manage the
    application. Follows the same job.company.employer_profile.user ownership
    path used by jobs.permissions.JobOwnerMixin, so there's one definition of
    "who owns this job" across both apps."""

    def test_func(self):
        if not super().test_func():
            return False
        application = self._get_application()
        return application.job.company.employer_profile.user_id == self.request.user.id

    def _get_application(self):
        return self.get_object()


class CanScheduleInterviewMixin(IsApplicationJobOwnerMixin):
    """Same as IsApplicationJobOwnerMixin, plus the application must be
    SHORTLISTED (FR-035: interviews only for shortlisted candidates)."""

    def test_func(self):
        if not super().test_func():
            return False
        from applications.models import Application  # local import avoids circular risk

        application = self._get_application()
        return application.status == Application.Status.SHORTLISTED
