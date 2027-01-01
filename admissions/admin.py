from django.contrib import admin

from .models import Admission


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "offering",
        "academic_year",
        "application_deadline",
        "verification_status",
        "is_published",
    )
    list_filter = (
        "verification_status",
        "is_published",
        "academic_year",
        "entrance_exam",
    )
    search_fields = ("title", "offering__course__name", "offering__college__name")
