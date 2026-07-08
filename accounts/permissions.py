from django.contrib.auth.mixins import UserPassesTestMixin

from accounts.models import User


class RoleRequiredMixin(UserPassesTestMixin):
    """Base CBV mixin enforcing NFR-SEC-05: role checks live at the view layer,
    not just hidden/shown links in a template. Subclass and set `allowed_roles`.
    """

    allowed_roles: tuple[str, ...] = ()
    # AccessMixin's default handle_no_permission already does the right thing:
    # anonymous users are redirected to login, authenticated users with the
    # wrong role get a 403.

    def test_func(self):
        user = self.request.user
        return user.is_authenticated and user.role in self.allowed_roles


class JobSeekerRequiredMixin(RoleRequiredMixin):
    allowed_roles = (User.Role.JOB_SEEKER,)


class EmployerRequiredMixin(RoleRequiredMixin):
    allowed_roles = (User.Role.EMPLOYER,)


class AdminRequiredMixin(RoleRequiredMixin):
    allowed_roles = (User.Role.ADMIN,)
