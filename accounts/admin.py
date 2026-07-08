from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.models import (
    Certificate,
    Education,
    EmployerProfile,
    Experience,
    JobSeekerProfile,
    Resume,
    User,
)


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_verified", "is_staff", "is_active")
    list_filter = ("role", "is_verified", "is_staff", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("Job Portal", {"fields": ("role", "is_verified", "phone")}),
    )


class EducationInline(admin.TabularInline):
    model = Education
    extra = 0


class ExperienceInline(admin.TabularInline):
    model = Experience
    extra = 0


class CertificateInline(admin.TabularInline):
    model = Certificate
    extra = 0


class ResumeInline(admin.TabularInline):
    model = Resume
    extra = 0


@admin.register(JobSeekerProfile)
class JobSeekerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "profile_completion")
    search_fields = ("user__username", "user__email")
    inlines = [EducationInline, ExperienceInline, CertificateInline, ResumeInline]


@admin.register(EmployerProfile)
class EmployerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "is_approved", "approved_at", "approved_by")
    list_filter = ("is_approved",)
    search_fields = ("user__username", "user__email")
