from django.contrib import admin

from .models import College


@admin.register(College)
class CollegeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "aishe_code",
        "state",
        "district",
        "college_type",
        "is_published",
    )
    list_filter = ("state", "college_type", "management", "is_published")
    search_fields = ("name", "aishe_code", "district", "affiliated_university_name")
