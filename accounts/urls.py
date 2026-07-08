from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from accounts import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("register/sent/", views.VerificationSentView.as_view(), name="verification_sent"),
    path(
        "verify/<str:uidb64>/<str:token>/",
        views.VerifyEmailView.as_view(),
        name="verify_email",
    ),
    path("verify/resend/", views.ResendVerificationView.as_view(), name="resend_verification"),
    path("login/", views.CustomLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("after-login/", views.RedirectAfterLoginView.as_view(), name="redirect_after_login"),
    path("account/", views.AccountHomeView.as_view(), name="account_home"),
    # Password reset (FR-006, FR-069, FR-070) — Django's built-in views/tokens,
    # only templates and URLs are ours.
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="accounts/password_reset.html",
            email_template_name="accounts/password_reset_email.txt",
            subject_template_name="accounts/password_reset_subject.txt",
            success_url=reverse_lazy("accounts:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/sent/",
        auth_views.PasswordResetDoneView.as_view(template_name="accounts/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "password-reset/confirm/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            success_url=reverse_lazy("accounts:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(template_name="accounts/password_reset_complete.html"),
        name="password_reset_complete",
    ),
    # Job seeker profile (FR-011–FR-017, FR-036–FR-039)
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("profile/edit/", views.ProfileEditView.as_view(), name="profile_edit"),
    path("profile/employer/edit/", views.EmployerProfileEditView.as_view(), name="employer_profile_edit"),
    path("profile/education/add/", views.EducationCreateView.as_view(), name="education_add"),
    path("profile/education/<int:pk>/edit/", views.EducationUpdateView.as_view(), name="education_edit"),
    path("profile/education/<int:pk>/delete/", views.EducationDeleteView.as_view(), name="education_delete"),
    path("profile/experience/add/", views.ExperienceCreateView.as_view(), name="experience_add"),
    path("profile/experience/<int:pk>/edit/", views.ExperienceUpdateView.as_view(), name="experience_edit"),
    path(
        "profile/experience/<int:pk>/delete/",
        views.ExperienceDeleteView.as_view(),
        name="experience_delete",
    ),
    path("profile/certificate/add/", views.CertificateCreateView.as_view(), name="certificate_add"),
    path(
        "profile/certificate/<int:pk>/edit/",
        views.CertificateUpdateView.as_view(),
        name="certificate_edit",
    ),
    path(
        "profile/certificate/<int:pk>/delete/",
        views.CertificateDeleteView.as_view(),
        name="certificate_delete",
    ),
    path("profile/resume/upload/", views.ResumeUploadView.as_view(), name="resume_upload"),
    path("profile/resume/<int:pk>/delete/", views.ResumeDeleteView.as_view(), name="resume_delete"),
    # M9 Phase 5b-ii (SEC-07) — controlled file downloads
    path("resumes/<int:pk>/download/", views.ResumeDownloadView.as_view(), name="resume_download"),
    path("photo/<int:user_id>/", views.ProfilePhotoView.as_view(), name="profile_photo"),
]
