from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import ProtectedError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views import View
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from accounts.forms import (
    CertificateForm,
    EducationForm,
    EmployerProfileForm,
    ExperienceForm,
    JobSeekerProfileForm,
    LoginForm,
    RegistrationForm,
    ResumeForm,
)
from accounts.models import Certificate, Education, Experience, Resume, User
from accounts.permissions import EmployerRequiredMixin, JobSeekerRequiredMixin
from accounts.services import recalculate_profile_completion, send_verification_email
from accounts.utils import email_verification_token
from companies.models import Company
from core.services import log_activity


class RegisterView(CreateView):
    model = User
    form_class = RegistrationForm
    template_name = "accounts/register.html"

    @transaction.atomic
    def form_valid(self, form):
        # Not calling super().form_valid(form): ModelFormMixin's version
        # saves the form AND immediately tries to build a redirect via
        # get_success_url(), which crashes without a success_url (User has
        # no get_absolute_url()). Every branch below returns its own
        # redirect, so only the save is actually needed here.
        self.object = form.save()
        user = self.object

        log_activity(
            user=user,
            action="user.register",
            description=f"Registered as {user.get_role_display()}",
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )

        # M10: employers provide minimal company details at registration
        # (name/industry/size — validated as required in
        # RegistrationForm.clean() when role=employer). employer_profile is
        # already available here: accounts.signals.create_role_profile runs
        # synchronously inside form.save() above (a post_save signal on
        # User), so the OneToOneField is guaranteed to exist by this point.
        # Slug uniqueness is handled by Company.save() itself (existing
        # seam, not duplicated here) — leaving slug blank lets it generate
        # one. Wrapped in the same @transaction.atomic as the rest of this
        # method, so a Company creation failure rolls back the User too,
        # rather than leaving an employer account with no company.
        if user.role == User.Role.EMPLOYER:
            Company.objects.create(
                employer_profile=user.employer_profile,
                name=form.cleaned_data["company_name"],
                industry=form.cleaned_data["company_industry"],
                size=form.cleaned_data["company_size"],
            )

        # M10: email verification (FR-002) removed entirely, including in
        # production — an explicit, confirmed policy decision (not a
        # dev-only convenience; the earlier settings.DEBUG gate built for
        # that purpose has been removed along with this). Every new
        # account is auto-verified and auto-logged-in immediately.
        #
        # This does NOT touch the M7 employer approval workflow:
        # DashboardRedirectView independently routes an unapproved
        # employer to dashboard:employer_pending regardless of
        # verification status (checked via EmployerProfile.is_approved, a
        # completely separate flag from is_active/is_verified) — so an
        # auto-logged-in, not-yet-approved employer still cannot reach the
        # real employer dashboard or post jobs.
        #
        # is_active (not is_verified) is the field that actually gates
        # login — VerifyEmailView (kept for backwards compat, no longer
        # reachable from normal registration) flips both together.
        # Setting only is_verified here would leave the account unable to
        # log in again normally after this session ends.
        user.is_active = True
        user.is_verified = True
        user.save(update_fields=["is_active", "is_verified"])
        # Explicit backend required: AUTHENTICATION_BACKENDS has 2 entries
        # (axes.backends.AxesStandaloneBackend + ModelBackend, added in M9
        # for SEC-09) — login() raises ValueError without an explicit
        # backend when more than one is configured. Verified this directly
        # before relying on it.
        login(self.request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(
            self.request,
            f"Welcome to JobFusion, {user.get_full_name() or user.username}! "
            "Your account has been created.",
        )
        return redirect("dashboard:home")


class VerificationSentView(TemplateView):
    template_name = "accounts/verification_sent.html"


class VerifyEmailView(View):
    def get(self, request, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = get_object_or_404(User, pk=uid)
        except (TypeError, ValueError, OverflowError):
            user = None

        if user is not None and email_verification_token.check_token(user, token):
            user.is_active = True
            user.is_verified = True
            user.save(update_fields=["is_active", "is_verified"])
            messages.success(request, "Your email is verified. You can now log in.")
            return redirect("accounts:login")

        messages.error(request, "This verification link is invalid or has expired.")
        return redirect("accounts:resend_verification")


class ResendVerificationView(View):
    template_name = "accounts/resend_verification.html"

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        email = request.POST.get("email", "").strip()
        user = User.objects.filter(email__iexact=email, is_active=False).first()
        if user:
            send_verification_email(user, request)
        # Same message regardless of whether the account exists, so this endpoint
        # can't be used to enumerate registered email addresses.
        messages.success(request, "If that account exists and is unverified, a new link has been sent.")
        return redirect("accounts:login")


class CustomLoginView(LoginView):
    form_class = LoginForm
    template_name = "accounts/login.html"

    def form_valid(self, form):
        remember_me = form.cleaned_data.get("remember_me")
        if not remember_me:
            self.request.session.set_expiry(0)  # expires on browser close
        login(self.request, form.get_user())
        return redirect(self.get_success_url())


class RedirectAfterLoginView(LoginRequiredMixin, View):
    """Landing page after login. Routes by role; each destination becomes a
    real dashboard once the Dashboard module (M6) is implemented — for now
    it's a minimal account-summary placeholder so the auth flow is demoable
    end to end.
    """

    def get(self, request):
        return redirect("dashboard:home")


class AccountHomeView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/account_home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["user"] = self.request.user
        return context


class JobSeekerProfileMixin(JobSeekerRequiredMixin):
    """Scopes every child-resource view (education/experience/certificate/resume)
    to the logged-in job seeker's own profile — RBAC alone (role check) isn't
    enough here, this also prevents one job seeker editing another's records
    (NFR-SEC-05)."""

    def get_queryset(self):
        return super().get_queryset().filter(profile=self.request.user.job_seeker_profile)


class ProfileView(JobSeekerRequiredMixin, TemplateView):
    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile = self.request.user.job_seeker_profile
        context["profile"] = profile
        context["education_list"] = profile.education.all()
        context["experience_list"] = profile.experience.all()
        context["certificate_list"] = profile.certificates.all()
        context["resume_list"] = profile.resumes.all()
        return context


class ProfileEditView(JobSeekerRequiredMixin, UpdateView):
    form_class = JobSeekerProfileForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Edit profile"}

    def get_object(self, queryset=None):
        return self.request.user.job_seeker_profile

    def form_valid(self, form):
        response = super().form_valid(form)
        recalculate_profile_completion(self.object)
        log_activity(
            user=self.request.user,
            action="profile.updated",
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        return response


class EmployerProfileEditView(EmployerRequiredMixin, UpdateView):
    form_class = EmployerProfileForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:account_home")
    extra_context = {"title": "Edit employer profile"}

    def get_object(self, queryset=None):
        return self.request.user.employer_profile


class EducationCreateView(JobSeekerRequiredMixin, CreateView):
    model = Education
    form_class = EducationForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Add education"}

    def form_valid(self, form):
        form.instance.profile = self.request.user.job_seeker_profile
        response = super().form_valid(form)
        recalculate_profile_completion(form.instance.profile)
        return response


class EducationUpdateView(JobSeekerProfileMixin, UpdateView):
    model = Education
    form_class = EducationForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Edit education"}


class EducationDeleteView(JobSeekerProfileMixin, DeleteView):
    model = Education
    template_name = "accounts/confirm_delete.html"
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        profile = self.object.profile
        response = super().form_valid(form)
        recalculate_profile_completion(profile)
        return response


class ExperienceCreateView(JobSeekerRequiredMixin, CreateView):
    model = Experience
    form_class = ExperienceForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Add experience"}

    def form_valid(self, form):
        form.instance.profile = self.request.user.job_seeker_profile
        response = super().form_valid(form)
        recalculate_profile_completion(form.instance.profile)
        return response


class ExperienceUpdateView(JobSeekerProfileMixin, UpdateView):
    model = Experience
    form_class = ExperienceForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Edit experience"}


class ExperienceDeleteView(JobSeekerProfileMixin, DeleteView):
    model = Experience
    template_name = "accounts/confirm_delete.html"
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        profile = self.object.profile
        response = super().form_valid(form)
        recalculate_profile_completion(profile)
        return response


class CertificateCreateView(JobSeekerRequiredMixin, CreateView):
    model = Certificate
    form_class = CertificateForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Add certificate"}

    def form_valid(self, form):
        form.instance.profile = self.request.user.job_seeker_profile
        return super().form_valid(form)


class CertificateUpdateView(JobSeekerProfileMixin, UpdateView):
    model = Certificate
    form_class = CertificateForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Edit certificate"}


class CertificateDeleteView(JobSeekerProfileMixin, DeleteView):
    model = Certificate
    template_name = "accounts/confirm_delete.html"
    success_url = reverse_lazy("accounts:profile")


class ResumeUploadView(JobSeekerRequiredMixin, CreateView):
    model = Resume
    form_class = ResumeForm
    template_name = "accounts/generic_form.html"
    success_url = reverse_lazy("accounts:profile")
    extra_context = {"title": "Upload resume"}

    def form_valid(self, form):
        profile = self.request.user.job_seeker_profile
        # Only one resume is "active" (the one applications snapshot) at a time.
        profile.resumes.update(is_active=False)
        form.instance.profile = profile
        form.instance.is_active = True
        response = super().form_valid(form)
        recalculate_profile_completion(profile)
        log_activity(
            user=self.request.user,
            action="resume.uploaded",
            description=self.object.file.name,
            ip_address=self.request.META.get("REMOTE_ADDR"),
        )
        return response


class ResumeDeleteView(JobSeekerProfileMixin, DeleteView):
    model = Resume
    template_name = "accounts/confirm_delete.html"
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        profile = self.object.profile
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                "This resume can't be deleted because it's attached to a submitted application.",
            )
            return redirect(self.success_url)
        recalculate_profile_completion(profile)
        return response


# ─── M9 Phase 5b-ii — controlled file downloads (SEC-07) ──────


class ResumeDownloadView(LoginRequiredMixin, View):
    """
    SEC-07: authenticated resume download, replacing direct MEDIA_URL access.

    Access control (Rule 12: distinct concerns, distinct checks):
    - Owner: the job seeker whose profile the resume belongs to
    - An employer whose company has received an application from this
      resume (an employer can only access resumes of their own applicants)
    - Admins
    - Anyone else: 404, not 403 (Rule 9 discipline — authorization failure
      looks like nonexistence, preventing PK enumeration against resumes
      that exist but belong to someone else)
    """

    def get(self, request, pk):
        resume = get_object_or_404(Resume, pk=pk)

        if not self._user_can_access(request.user, resume):
            raise Http404("Resume not found")

        if not resume.file or not resume.file.storage.exists(resume.file.name):
            raise Http404("Resume file not available")

        return FileResponse(
            resume.file.open("rb"),
            as_attachment=True,
            filename=self._download_filename(resume),
            content_type="application/pdf",
        )

    def _user_can_access(self, user, resume):
        if resume.profile.user_id == user.id:
            return True
        if user.role == User.Role.ADMIN:
            return True
        if user.role == User.Role.EMPLOYER:
            return self._employer_has_application(user, resume)
        return False

    def _employer_has_application(self, employer_user, resume):
        """The security-critical check — an employer can only access
        resumes from applicants who applied to their own company's jobs."""
        from applications.models import Application

        employer_profile = employer_user.employer_profile
        if not hasattr(employer_profile, "company"):
            return False
        return Application.objects.filter(
            resume=resume, job__company=employer_profile.company
        ).exists()

    def _download_filename(self, resume):
        return f"{resume.profile.user.username}_resume.pdf"


class ProfilePhotoView(LoginRequiredMixin, View):
    """
    SEC-07: profile photo access for authenticated users, replacing direct
    MEDIA_URL access. Photos are far less sensitive than resumes — no
    per-object ownership check beyond being logged in, matching FR intent
    that a job seeker's photo is visible wherever their profile is shown.
    """

    def get(self, request, user_id):
        target_user = get_object_or_404(User, id=user_id)

        if not hasattr(target_user, "job_seeker_profile"):
            raise Http404("Photo not available")

        profile = target_user.job_seeker_profile
        if not profile.photo or not profile.photo.storage.exists(profile.photo.name):
            raise Http404("Photo not available")

        return FileResponse(profile.photo.open("rb"), as_attachment=False)
