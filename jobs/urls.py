from django.urls import path

from jobs import views

app_name = "jobs"

urlpatterns = [
    path("", views.JobListView.as_view(), name="list"),
    path("mine/", views.EmployerJobListView.as_view(), name="my_jobs"),
    path("create/", views.JobCreateView.as_view(), name="create"),
    path("saved/", views.SavedJobsListView.as_view(), name="saved_list"),
    path("<slug:slug>/", views.JobDetailView.as_view(), name="detail"),
    path("<slug:slug>/edit/", views.JobUpdateView.as_view(), name="edit"),
    path("<slug:slug>/delete/", views.JobDeleteView.as_view(), name="delete"),
    path("<slug:slug>/submit/", views.JobSubmitForReviewView.as_view(), name="submit"),
    path("<slug:slug>/archive/", views.JobArchiveView.as_view(), name="archive"),
    path("<slug:slug>/save/", views.SaveJobView.as_view(), name="save"),
    path("<slug:slug>/unsave/", views.UnsaveJobView.as_view(), name="unsave"),
]
