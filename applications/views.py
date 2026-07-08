from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import DetailView, FormView, ListView

from accounts.permissions import EmployerRequiredMixin, JobSeekerRequiredMixin
from applications.exceptions import ApplicationError
from applications.forms import ApplicationForm, ApplicationStatusForm, InterviewForm
from applications.models import Application
from applications.permissions import (
    CanScheduleInterviewMixin,
    IsApplicationJobOwnerMixin,
    IsApplicationOwnerMixin,
)
from applications.services import change_application_status, schedule_interview, submit_application
from jobs.models import Job


class ApplyToJobView(LoginRequiredMixin, JobSeekerRequiredMixin, FormView):
    """FR-030: one-click apply. Renders a confirm page showing the job + the
    seeker's active resume + an optional cover letter."""

    form_class = ApplicationForm
    template_name = "applications/apply_confirm.html"

    def dispatch(self, request, *args, **kwargs):
        self.job = get_object_or_404(
            Job.objects.select_related("company", "category"),
            slug=self.kwargs["slug"],
        )
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["job"] = self.job
        seeker = self.request.user.job_seeker_profile
        ctx["active_resume"] = seeker.resumes.filter(is_active=True).first()
        ctx["existing_application"] = Application.objects.filter(
            job=self.job, job_seeker=seeker
        ).first()
        return ctx

    def form_valid(self, form):
        try:
            application = submit_application(
                job=self.job,
                job_seeker=self.request.user.job_seeker_profile,
                cover_letter=form.cleaned_data.get("cover_letter", ""),
            )
        except ApplicationError as exc:
            messages.error(self.request, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, "Application submitted successfully.")
        return redirect(application.get_absolute_url())


class MyApplicationsListView(LoginRequiredMixin, JobSeekerRequiredMixin, ListView):
    """FR-032: seeker tracks their applications, filterable by status."""

    model = Application
    template_name = "applications/my_applications.html"
    context_object_name = "applications"
    paginate_by = 20  # NFR-PERF-02

    def get_queryset(self):
        qs = (
            Application.objects.filter(job_seeker=self.request.user.job_seeker_profile)
            .select_related("job", "job__company", "resume")
            .prefetch_related("interviews")
        )
        status = self.request.GET.get("status")
        if status in dict(Application.Status.choices):
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Application.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        query = self.request.GET.copy()
        query.pop("page", None)
        ctx["querystring"] = query.urlencode()
        return ctx


class ApplicationDetailView(IsApplicationOwnerMixin, DetailView):
    """Seeker views their own application + latest interview info."""

    template_name = "applications/application_detail.html"
    context_object_name = "application"

    def get_queryset(self):
        return (
            Application.objects.select_related("job", "job__company", "resume", "job_seeker__user")
            .prefetch_related("interviews")
        )


class JobApplicantsListView(LoginRequiredMixin, EmployerRequiredMixin, ListView):
    """FR-033: employer views/filters/sorts applicants for one of their own jobs."""

    template_name = "applications/job_applicants.html"
    context_object_name = "applications"
    paginate_by = 20

    def dispatch(self, request, *args, **kwargs):
        # Ownership check follows the exact job.company.employer_profile.user
        # path audited from jobs.permissions.JobOwnerMixin in Phase 3.
        self.job = get_object_or_404(
            Job.objects.select_related("company", "company__employer_profile__user"),
            slug=self.kwargs["slug"],
        )
        if self.job.company.employer_profile.user_id != request.user.id:
            raise PermissionDenied()
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = (
            Application.objects.filter(job=self.job)
            .select_related("job_seeker__user", "resume")
            .prefetch_related("interviews")
        )
        status = self.request.GET.get("status")
        if status in dict(Application.Status.choices):
            qs = qs.filter(status=status)
        sort = self.request.GET.get("sort", "-applied_at")
        # Whitelist sort keys to prevent arbitrary ORDER BY injection.
        if sort in {"-applied_at", "applied_at", "status"}:
            qs = qs.order_by(sort)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["job"] = self.job
        ctx["status_choices"] = Application.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        ctx["current_sort"] = self.request.GET.get("sort", "-applied_at")
        query = self.request.GET.copy()
        query.pop("page", None)
        ctx["querystring"] = query.urlencode()
        return ctx


class ApplicantDetailView(IsApplicationJobOwnerMixin, DetailView):
    """Employer sees the full applicant profile, resume link, cover letter,
    current status, interview history, and the status-change form."""

    template_name = "applications/applicant_detail.html"
    context_object_name = "application"

    def get_queryset(self):
        return (
            Application.objects.select_related("job", "job__company", "job_seeker__user", "resume")
            .prefetch_related(
                "interviews",
                "job_seeker__education",
                "job_seeker__experience",
                "job_seeker__certificates",
                "job_seeker__skills",
            )
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_form"] = ApplicationStatusForm(application=self.object)
        return ctx


class UpdateApplicationStatusView(IsApplicationJobOwnerMixin, FormView):
    """FR-034: shortlist/reject/etc. POST-only — there's nothing to render
    on GET, the form lives on the applicant detail page."""

    form_class = ApplicationStatusForm
    http_method_names = ["post"]

    def _get_application(self):
        """Required per the Phase 3 FormView flag — FormView has no
        get_object(). Cached on self so test_func()/get_form_kwargs()/
        form_valid() share one query."""
        if not hasattr(self, "_application"):
            self._application = get_object_or_404(
                Application.objects.select_related("job", "job__company", "job_seeker__user"),
                pk=self.kwargs["pk"],
            )
        return self._application

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["application"] = self._get_application()
        return kwargs

    def form_valid(self, form):
        application = self._get_application()
        try:
            change_application_status(
                application=application,
                new_status=form.cleaned_data["new_status"],
                actor=self.request.user,
            )
        except ApplicationError as exc:
            messages.error(self.request, str(exc))
        else:
            messages.success(self.request, f"Status updated to '{application.get_status_display()}'.")
        return redirect(application.get_employer_url())

    def form_invalid(self, form):
        application = self._get_application()
        for error in form.errors.get("new_status", []):
            messages.error(self.request, error)
        return redirect(application.get_employer_url())


class ScheduleInterviewView(CanScheduleInterviewMixin, FormView):
    """FR-035: schedule an interview for a SHORTLISTED application."""

    form_class = InterviewForm
    template_name = "applications/schedule_interview.html"

    def _get_application(self):
        if not hasattr(self, "_application"):
            self._application = get_object_or_404(
                Application.objects.select_related("job", "job__company", "job_seeker__user"),
                pk=self.kwargs["pk"],
            )
        return self._application

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["application"] = self._get_application()
        return ctx

    def form_valid(self, form):
        application = self._get_application()
        try:
            schedule_interview(
                application=application,
                scheduled_at=form.cleaned_data["scheduled_at"],
                mode=form.cleaned_data["mode"],
                location_or_link=form.cleaned_data["location_or_link"],
                notes=form.cleaned_data.get("notes", ""),
                actor=self.request.user,
            )
        except ApplicationError as exc:
            messages.error(self.request, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, "Interview scheduled.")
        return redirect(application.get_employer_url())
