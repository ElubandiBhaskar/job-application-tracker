from django.contrib import admin

from .models import Company, Interview, JobApplication, StatusHistory


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "industry", "location")
    search_fields = ("name", "owner__email")


class InterviewInline(admin.TabularInline):
    model = Interview
    extra = 0


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ("job_title", "company", "owner", "status", "applied_date")
    list_filter = ("status", "work_mode")
    search_fields = ("job_title", "company__name", "owner__email")
    inlines = [InterviewInline]


admin.site.register(StatusHistory)
