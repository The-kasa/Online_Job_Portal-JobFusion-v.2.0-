from django.contrib import admin

from applications.models import Application, Interview


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("id", "job", "job_seeker", "status", "applied_at")
    list_filter = ("status", "applied_at")
    search_fields = ("job__title", "job_seeker__user__email", "job_seeker__user__username")
    # NOTE: "resume" intentionally omitted from autocomplete_fields — accounts.Resume
    # is only registered as a TabularInline under JobSeekerProfileAdmin, not as its
    # own ModelAdmin with search_fields, so Django's admin checks reject it as an
    # autocomplete target. Registering Resume standalone is an accounts/ (M3) change,
    # out of scope here — flagged for you rather than done silently.
    autocomplete_fields = ("job", "job_seeker")
    readonly_fields = ("applied_at", "updated_at")
    list_select_related = ("job", "job_seeker__user")


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ("id", "application", "scheduled_at", "mode", "status")
    list_filter = ("mode", "status", "scheduled_at")
    autocomplete_fields = ("application",)
    readonly_fields = ("created_at",)
