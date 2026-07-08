from django.urls import path

from core import views

app_name = "core"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("about/", views.AboutView.as_view(), name="about"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    path("contact/success/", views.ContactSuccessView.as_view(), name="contact_success"),
    # Job Seeker resources
    path("career-advice/", views.CareerAdviceView.as_view(), name="career_advice"),
    path("resume-tips/", views.ResumeTipsView.as_view(), name="resume_tips"),
    path("success-stories/", views.SuccessStoriesView.as_view(), name="success_stories"),
    # Employer resources
    path("pricing/", views.PricingView.as_view(), name="pricing"),
    path("employer-resources/", views.EmployerResourcesView.as_view(), name="employer_resources"),
    # Company / Legal
    path("privacy-policy/", views.PrivacyPolicyView.as_view(), name="privacy_policy"),
    path("terms-of-service/", views.TermsOfServiceView.as_view(), name="terms_of_service"),
    path("help-center/", views.HelpCenterView.as_view(), name="help_center"),
]
