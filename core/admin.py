from django.contrib import admin

from core.models import ContactMessage, Skill


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    """No dedicated admin-panel inbox exists yet, so Django admin is the
    working triage surface — status is list_editable so an admin can
    mark items read/replied/spam without opening each one."""

    list_display = ("full_name", "email", "subject", "user_type", "inquiry_type", "status", "created_at")
    list_filter = ("status", "user_type", "inquiry_type")
    list_editable = ("status",)
    search_fields = ("full_name", "email", "subject", "message")
    readonly_fields = (
        "full_name", "email", "phone", "user_type", "inquiry_type",
        "subject", "message", "submitted_by", "created_at",
    )
