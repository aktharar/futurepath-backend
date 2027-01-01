from django.contrib import admin

from .models import CounsellorProfile


@admin.register(CounsellorProfile)
class CounsellorProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "experience_years", "is_approved", "updated_at")
    list_filter = ("is_approved",)
    search_fields = ("user__email", "user__first_name", "user__last_name")
