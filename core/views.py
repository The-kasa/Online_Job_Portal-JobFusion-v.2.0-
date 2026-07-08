from django.contrib import messages
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, TemplateView

from accounts.models import User
from companies.models import Company
from core.forms import ContactForm
from core.models import ContactMessage, SiteSettings
from jobs.models import Job
from notifications.services import notify


class HomeView(TemplateView):
    """Public landing page — JobFusion branding (M10 rebrand/redesign).

    Stats + featured jobs added here (not computed in the template, since
    Django templates can't query the ORM) — same filter shape as
    jobs.views.JobListView.get_queryset(), reused for consistency (Rule 8).
    """

    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["total_jobs"] = Job.objects.filter(status=Job.Status.PUBLISHED).count()
        context["total_companies"] = Company.objects.count()
        context["total_seekers"] = User.objects.filter(role=User.Role.JOB_SEEKER).count()
        context["featured_jobs"] = (
            Job.objects.filter(status=Job.Status.PUBLISHED, deadline__gte=timezone.localdate())
            .select_related("company", "category")
            .order_by("-created_at")[:6]
        )
        return context


class AboutView(TemplateView):
    """M10 UI polish — static placeholder page so the footer/nav's "About
    Us" link resolves to a real page rather than a dead end. Content is
    intentionally minimal; not a documented FR."""

    template_name = "core/about.html"


class ContactView(CreateView):
    """M10 — Merojob-inspired 2-column Contact Us page (was a static
    placeholder). Left column reads from the existing SiteSettings
    singleton (contact_email/contact_phone/social URLs, already
    editable by admins via dashboard:admin_site_settings) rather than
    hardcoding a fictional address — this is a demo project with no
    real office."""

    model = ContactMessage
    form_class = ContactForm
    template_name = "core/contact.html"
    success_url = reverse_lazy("core:contact_success")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["site_settings"] = SiteSettings.load()
        return context

    def form_valid(self, form):
        if self.request.user.is_authenticated:
            form.instance.submitted_by = self.request.user
        response = super().form_valid(form)
        self._notify_admins(form.instance)
        messages.success(self.request, "Thank you! Your message has been received. We'll respond soon.")
        return response

    def _notify_admins(self, contact_message):
        admins = User.objects.filter(role=User.Role.ADMIN, is_active=True)
        for admin in admins:
            notify(
                user=admin,
                type="contact.new_message",
                message=f"New contact message from {contact_message.full_name}: {contact_message.subject}",
                related_url=reverse("admin:core_contactmessage_change", args=[contact_message.pk]),
            )


class ContactSuccessView(TemplateView):
    """Separate page (not just a message + redirect back to the form) so a
    page refresh after submitting doesn't re-POST the form."""

    template_name = "core/contact_success.html"


# ═══════════════════════════════════════════════════════════════
# M10 — Static footer content pages (were dead links)
# ═══════════════════════════════════════════════════════════════


class CareerAdviceView(TemplateView):
    template_name = "core/career_advice.html"


class ResumeTipsView(TemplateView):
    template_name = "core/resume_tips.html"


class SuccessStoriesView(TemplateView):
    template_name = "core/success_stories.html"


class PricingView(TemplateView):
    template_name = "core/pricing.html"


class EmployerResourcesView(TemplateView):
    template_name = "core/employer_resources.html"


class PrivacyPolicyView(TemplateView):
    template_name = "core/privacy_policy.html"


class TermsOfServiceView(TemplateView):
    template_name = "core/terms_of_service.html"


class HelpCenterView(TemplateView):
    template_name = "core/help_center.html"
