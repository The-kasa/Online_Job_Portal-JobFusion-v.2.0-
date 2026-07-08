"""
Views for the notifications app.

FR-042: in-app notification inbox with read/unread indicator.
User-scoped only — users see and manage their own notifications.
Admins have no special view here; audit trails are separate
(dashboard admin URLs).
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from notifications.models import Notification


class NotificationListView(LoginRequiredMixin, ListView):
    """
    FR-042: user's own notification inbox.

    URL: /notifications/
    Method: GET
    """

    model = Notification
    template_name = "notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 20  # NFR-PERF-02

    def get_queryset(self):
        # User-scoped — only own notifications, ever. Meta.ordering
        # ('-created_at') applies; no annotate, so Rule 3 doesn't apply.
        return Notification.objects.filter(user=self.request.user)


class MarkNotificationReadView(LoginRequiredMixin, View):
    """
    Mark one notification as read, then redirect.

    Redirect target: notification.related_url if set, else the inbox.
    This turns a "see something in the badge → click it" flow into a
    single action that reads AND navigates.

    URL: /notifications/<int:pk>/read/
    Method: POST only (CSRF-protected mutation)
    """

    http_method_names = ["post"]

    def post(self, request, pk):
        # get_object_or_404 with user filter — users cannot mark another
        # user's notification read (Rule 9 discipline: authorization at
        # the query, not a post-hoc check). If the notification belongs
        # to someone else, this 404s — it doesn't 403.
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        notification.mark_read()  # Rule 10: is_read + read_at atomic

        if notification.related_url:
            return redirect(notification.related_url)
        return redirect("notifications:list")


class MarkAllReadView(LoginRequiredMixin, View):
    """
    Mark all unread notifications for the current user as read.

    Uses .update() for efficiency — one UPDATE query regardless of how
    many rows. This bypasses Notification.mark_read()'s Python-level
    flip, but the DB check constraint (Rule 10 at the DB layer, Phase 1)
    still enforces is_read + read_at consistency since both fields are
    set together here.

    URL: /notifications/read-all/
    Method: POST only
    """

    http_method_names = ["post"]

    def post(self, request):
        updated_count = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True,
            read_at=timezone.now(),
        )

        if updated_count:
            messages.success(
                request,
                f"Marked {updated_count} notification"
                f"{'s' if updated_count != 1 else ''} as read.",
            )
        else:
            messages.info(request, "No unread notifications.")

        return redirect("notifications:list")
