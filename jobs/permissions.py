from accounts.permissions import EmployerRequiredMixin
from jobs.models import Job


class JobOwnerMixin(EmployerRequiredMixin):
    """Scopes job edit/delete/publish/archive views to jobs posted under the
    logged-in employer's own company — role check alone would let one
    employer edit another's job postings (NFR-SEC-05).

    Defined against Job directly (rather than calling super().get_queryset())
    so this works both on generic views that provide get_queryset
    (ListView/UpdateView/DeleteView) and on plain View subclasses that don't
    (JobSubmitForReviewView, JobArchiveView)."""

    def get_queryset(self):
        return Job.objects.filter(company__employer_profile__user=self.request.user)
