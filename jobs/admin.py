from django.contrib import admin

from jobs.models import Job, JobCategory


@admin.register(JobCategory)
class JobCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company",
        "category",
        "job_type",
        "status",
        "is_featured",
        "deadline",
        "created_at",
    )
    list_filter = ("status", "job_type", "experience_level", "is_remote", "is_featured")
    list_editable = ("status", "is_featured")
    search_fields = ("title", "company__name", "location")
    prepopulated_fields = {"slug": ("title",)}
    autocomplete_fields = ("company", "category")
    filter_horizontal = ("required_skills",)
