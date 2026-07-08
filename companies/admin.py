from django.contrib import admin

from companies.models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "employer_profile", "industry", "size", "created_at")
    search_fields = ("name", "employer_profile__user__username")
    prepopulated_fields = {"slug": ("name",)}
