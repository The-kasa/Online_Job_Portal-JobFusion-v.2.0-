from django.urls import path

from applications import views

app_name = "applications"

urlpatterns = [
    # Job Seeker
    path("jobs/<slug:slug>/apply/", views.ApplyToJobView.as_view(), name="apply"),
    path("mine/", views.MyApplicationsListView.as_view(), name="mine"),
    path("<int:pk>/", views.ApplicationDetailView.as_view(), name="detail"),
    # Employer
    path("manage/job/<slug:slug>/", views.JobApplicantsListView.as_view(), name="job_applicants"),
    path("manage/<int:pk>/", views.ApplicantDetailView.as_view(), name="applicant_detail"),
    path("manage/<int:pk>/status/", views.UpdateApplicationStatusView.as_view(), name="update_status"),
    path(
        "manage/<int:pk>/interview/",
        views.ScheduleInterviewView.as_view(),
        name="schedule_interview",
    ),
]
