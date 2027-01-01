from django.contrib import admin

from .models import (
    GuardianConsent,
    Recommendation,
    SavedItem,
    StudentInterest,
    StudentProfile,
    StudentSubjectMark,
)


class StudentSubjectMarkInline(admin.TabularInline):
    model = StudentSubjectMark
    extra = 0


class StudentInterestInline(admin.TabularInline):
    model = StudentInterest
    extra = 0


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "stream", "board", "academic_year", "district")
    list_filter = ("stream", "board", "academic_year", "district")
    search_fields = ("user__email", "user__first_name", "user__last_name")
    inlines = (StudentSubjectMarkInline, StudentInterestInline)


@admin.register(GuardianConsent)
class GuardianConsentAdmin(admin.ModelAdmin):
    list_display = ("student", "guardian_name", "guardian_email", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("student__user__email", "guardian_email", "guardian_name")


@admin.register(StudentSubjectMark)
class StudentSubjectMarkAdmin(admin.ModelAdmin):
    list_display = ("student", "subject", "marks_obtained", "max_marks", "updated_at")
    search_fields = ("student__user__email", "subject")
    list_filter = ("subject",)


@admin.register(StudentInterest)
class StudentInterestAdmin(admin.ModelAdmin):
    list_display = ("student", "interest", "priority", "created_at")
    search_fields = ("student__user__email", "interest")
    list_filter = ("priority",)


@admin.register(SavedItem)
class SavedItemAdmin(admin.ModelAdmin):
    list_display = ("student", "content_type", "object_id", "created_at")
    search_fields = ("student__user__email",)


@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ("student", "career", "match_score", "is_ai_generated", "created_at")
    list_filter = ("is_ai_generated",)
    search_fields = ("student__user__email", "career__name")
