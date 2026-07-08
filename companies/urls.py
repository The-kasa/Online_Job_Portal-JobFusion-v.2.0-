from django.urls import path

from companies import views

app_name = "companies"

urlpatterns = [
    path("manage/", views.CompanyManageView.as_view(), name="manage"),
    path("<slug:slug>/", views.CompanyDetailView.as_view(), name="detail"),
    # M9 Phase 5b-ii (SEC-07) — controlled file download
    path("<slug:slug>/logo/", views.CompanyLogoView.as_view(), name="company_logo"),
]
