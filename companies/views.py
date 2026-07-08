from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView

from accounts.permissions import EmployerRequiredMixin
from companies.forms import CompanyForm
from companies.models import Company
from jobs.models import Job


class CompanyManageView(EmployerRequiredMixin, View):
    """Single view for both creating and editing the employer's company profile —
    an employer has at most one company (1–1 relationship), so there's no
    separate "create" vs "update" URL to keep straight."""

    template_name = "companies/company_form.html"

    def get_company(self, request):
        return Company.objects.filter(employer_profile=request.user.employer_profile).first()

    def get(self, request):
        company = self.get_company(request)
        form = CompanyForm(instance=company)
        return render(request, self.template_name, {"form": form, "company": company})

    def post(self, request):
        company = self.get_company(request)
        form = CompanyForm(request.POST, request.FILES, instance=company)
        if form.is_valid():
            company = form.save(commit=False)
            company.employer_profile = request.user.employer_profile
            company.save()
            messages.success(request, "Company profile saved.")
            return redirect("companies:detail", slug=company.slug)
        return render(request, self.template_name, {"form": form, "company": company})


class CompanyDetailView(DetailView):
    model = Company
    template_name = "companies/company_detail.html"
    context_object_name = "company"
    slug_url_kwarg = "slug"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["open_jobs"] = self.object.jobs.filter(
            status=Job.Status.PUBLISHED, deadline__gte=timezone.localdate()
        )
        return context


class CompanyLogoView(View):
    """
    SEC-07: company logo access, replacing direct MEDIA_URL access.

    Publicly accessible (no login required) — company logos already appear
    on public job listings and company detail pages (CompanyDetailView has
    no login requirement either). This view exists to eliminate direct
    MEDIA_URL access for consistency, not to add authorization. Do not
    "helpfully" add LoginRequiredMixin here — it would contradict
    CompanyDetailView's own public access.
    """

    def get(self, request, slug):
        company = get_object_or_404(Company, slug=slug)

        if not company.logo or not company.logo.storage.exists(company.logo.name):
            raise Http404("Logo not available")

        return FileResponse(company.logo.open("rb"), as_attachment=False)
