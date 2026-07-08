from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import F
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.permissions import EmployerRequiredMixin, JobSeekerRequiredMixin
from core.services import log_activity
from jobs.forms import JobForm, JobSearchForm
from jobs.models import Job, SavedJob
from jobs.permissions import JobOwnerMixin
from jobs.services import annotate_applicant_counts, get_saved_jobs, save_job, unsave_job


class JobListView(ListView):
    """Public job search (FR-043–FR-045). AJAX live search/autocomplete are
    Advanced/Phase-2 (docs/05_mvp_scope.md) — this is the classic
    form-submit-and-reload baseline."""

    model = Job
    template_name = "jobs/job_list.html"
    context_object_name = "jobs"
    paginate_by = 12

    def get_queryset(self):
        queryset = (
            Job.objects.filter(status=Job.Status.PUBLISHED, deadline__gte=timezone.localdate())
            .select_related("company", "category")
        )
        self.search_form = JobSearchForm(self.request.GET or None)
        if not self.search_form.is_valid():
            return queryset

        data = self.search_form.cleaned_data
        if data.get("q"):
            queryset = queryset.filter(title__icontains=data["q"]) | queryset.filter(
                description__icontains=data["q"]
            )
        if data.get("category"):
            queryset = queryset.filter(category=data["category"])
        if data.get("location"):
            queryset = queryset.filter(location__icontains=data["location"])
        if data.get("job_type"):
            queryset = queryset.filter(job_type=data["job_type"])
        if data.get("experience_level"):
            queryset = queryset.filter(experience_level=data["experience_level"])
        if data.get("is_remote"):
            queryset = queryset.filter(is_remote=True)

        sort = data.get("sort") or "-created_at"
        queryset = queryset.order_by(sort)
        return queryset.distinct()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = self.search_form
        query = self.request.GET.copy()
        query.pop("page", None)
        context["querystring"] = query.urlencode()

        # M8b-i integration point: precompute saved job IDs for the
        # template's per-row Save/Unsave button state, avoiding N+1
        # (Rule 6). Empty set (no query) for anonymous/non-seeker users.
        saved_job_ids = set()
        user = self.request.user
        if user.is_authenticated and hasattr(user, "job_seeker_profile"):
            saved_job_ids = set(
                SavedJob.objects.filter(job_seeker=user.job_seeker_profile).values_list(
                    "job_id", flat=True
                )
            )
        context["saved_job_ids"] = saved_job_ids

        return context


class JobDetailView(DetailView):
    model = Job
    template_name = "jobs/job_detail.html"
    context_object_name = "job"
    slug_url_kwarg = "slug"

    def get_object(self, queryset=None):
        job = super().get_object(queryset)
        user = self.request.user
        is_owner = (
            user.is_authenticated
            and hasattr(user, "employer_profile")
            and hasattr(user.employer_profile, "company")
            and job.company.employer_profile_id == user.employer_profile.id
        )
        if job.status != Job.Status.PUBLISHED and not is_owner and not user.is_staff:
            raise Http404("No job found matching the query")
        return job

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        Job.objects.filter(pk=self.object.pk).update(views_count=F("views_count") + 1)
        return response

    def get_context_data(self, **kwargs):
        # Approved M4 integration point (Phase 0 Risk #1): the Apply button
        # on this page (applications app) needs to know whether the current
        # job seeker already applied and has a resume to apply with.
        ctx = super().get_context_data(**kwargs)
        ctx["job_is_closed"] = self.object.deadline < timezone.localdate()

        user = self.request.user
        ctx["already_applied"] = False
        ctx["has_active_resume"] = False
        ctx["user_application_id"] = None
        # M8b-i integration point: is this job already saved by the current
        # job seeker? Single-job boolean, matching the shape JobListView
        # uses a set() for (Rule 6 — no per-row query needed for one job).
        ctx["is_saved"] = False

        if user.is_authenticated and getattr(user, "role", None) == "job_seeker":
            # Local import: jobs must not hard-depend on applications at module load time.
            from applications.models import Application

            seeker = getattr(user, "job_seeker_profile", None)
            if seeker is not None:
                ctx["has_active_resume"] = seeker.resumes.filter(is_active=True).exists()
                application = (
                    Application.objects.filter(job=self.object, job_seeker=seeker).only("id").first()
                )
                if application is not None:
                    ctx["already_applied"] = True
                    ctx["user_application_id"] = application.pk
                ctx["is_saved"] = SavedJob.objects.filter(
                    job=self.object, job_seeker=seeker
                ).exists()

        # M7 integration point (Phase 5a): job_detail.html is the only page an
        # admin can reach any given published job from — there is no admin-facing
        # "browse all published jobs" list. The suspend form lives here rather
        # than a dedicated admin list view.
        if user.is_authenticated and getattr(user, "role", None) == "admin":
            if self.object.status == Job.Status.PUBLISHED:
                # Local import: jobs must not hard-depend on dashboard at module load time.
                from dashboard.forms import SuspendJobForm

                ctx["suspend_job_form"] = SuspendJobForm()

        return ctx


class EmployerJobListView(JobOwnerMixin, ListView):
    model = Job
    template_name = "jobs/employer_job_list.html"
    context_object_name = "jobs"
    paginate_by = 20

    def get_queryset(self):
        # annotate() introduces a GROUP BY, which makes Django drop the
        # model's default Meta.ordering for pagination purposes — reapply it
        # explicitly so pages stay stable (NFR-PERF-02).
        return annotate_applicant_counts(queryset=super().get_queryset()).order_by("-created_at")


class JobCreateView(EmployerRequiredMixin, CreateView):
    model = Job
    form_class = JobForm
    template_name = "jobs/job_form.html"

    def get(self, request, *args, **kwargs):
        guard = self._guard()
        if guard:
            return guard
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        guard = self._guard()
        if guard:
            return guard
        return super().post(request, *args, **kwargs)

    def _guard(self):
        """FR-019: employer must be approved and have a company profile
        before posting jobs."""
        employer_profile = self.request.user.employer_profile
        if not employer_profile.is_approved:
            messages.error(
                self.request,
                "Your employer account must be approved by an admin before you can post jobs.",
            )
            return redirect("accounts:account_home")
        if not hasattr(employer_profile, "company"):
            messages.error(self.request, "Create your company profile before posting a job.")
            return redirect("companies:manage")
        return None

    def form_valid(self, form):
        form.instance.company = self.request.user.employer_profile.company
        messages.success(self.request, "Job saved as a draft. Submit it for review when you're ready.")
        response = super().form_valid(form)
        log_activity(
            user=self.request.user,
            action="job.posted",
            description=self.object.title,
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        return response

    def get_success_url(self):
        return reverse_lazy("jobs:my_jobs")


class JobUpdateView(JobOwnerMixin, UpdateView):
    model = Job
    form_class = JobForm
    template_name = "jobs/job_form.html"

    def get_success_url(self):
        return reverse_lazy("jobs:my_jobs")


class JobDeleteView(JobOwnerMixin, DeleteView):
    model = Job
    template_name = "jobs/job_confirm_delete.html"
    success_url = reverse_lazy("jobs:my_jobs")


class JobSubmitForReviewView(JobOwnerMixin, View):
    def post(self, request, slug):
        job = self.get_queryset().filter(slug=slug).first()
        if job is None:
            raise Http404
        if job.status != Job.Status.DRAFT:
            messages.error(request, "Only draft jobs can be submitted for review.")
        else:
            job.status = Job.Status.PENDING_APPROVAL
            job.save(update_fields=["status"])
            messages.success(request, "Job submitted for admin review.")
        return redirect("jobs:my_jobs")


class JobArchiveView(JobOwnerMixin, View):
    def post(self, request, slug):
        job = self.get_queryset().filter(slug=slug).first()
        if job is None:
            raise Http404
        if job.status not in (Job.Status.PUBLISHED, Job.Status.PENDING_APPROVAL):
            messages.error(request, "Only published or pending jobs can be archived.")
        else:
            job.status = Job.Status.ARCHIVED
            job.save(update_fields=["status"])
            messages.success(request, "Job archived.")
        return redirect("jobs:my_jobs")


class SaveJobView(LoginRequiredMixin, JobSeekerRequiredMixin, View):
    """FR-077: save a job for later. POST-only, idempotent per save_job()."""

    http_method_names = ["post"]

    def post(self, request, slug):
        job = get_object_or_404(Job, slug=slug)
        saved, created = save_job(job_seeker=request.user.job_seeker_profile, job=job)
        if created:
            messages.success(request, f"Saved '{job.title}'.")
        else:
            messages.info(request, f"'{job.title}' was already in your saved jobs.")
        return redirect(request.META.get("HTTP_REFERER") or reverse("jobs:detail", args=[slug]))


class UnsaveJobView(LoginRequiredMixin, JobSeekerRequiredMixin, View):
    """FR-077 (inverse): unsave a job. POST-only, idempotent per unsave_job()."""

    http_method_names = ["post"]

    def post(self, request, slug):
        job = get_object_or_404(Job, slug=slug)
        deleted = unsave_job(job_seeker=request.user.job_seeker_profile, job=job)
        if deleted:
            messages.success(request, f"Removed '{job.title}' from saved jobs.")
        else:
            messages.info(request, f"'{job.title}' was not in your saved jobs.")
        return redirect(request.META.get("HTTP_REFERER") or reverse("jobs:detail", args=[slug]))


class SavedJobsListView(LoginRequiredMixin, JobSeekerRequiredMixin, ListView):
    """FR-078: job seeker's saved jobs list."""

    template_name = "jobs/saved_jobs.html"
    context_object_name = "saved_jobs"
    paginate_by = 20  # NFR-PERF-02

    def get_queryset(self):
        return get_saved_jobs(job_seeker=self.request.user.job_seeker_profile)
