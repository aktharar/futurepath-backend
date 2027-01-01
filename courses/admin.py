from django.contrib import admin

from .models import (
    CareerCourse,
    Course,
    CourseEligibility,
    CourseOffering,
    CourseStream,
    EntranceExam,
)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "duration", "verification_status", "is_published")
    list_filter = ("is_published", "verification_status", "streams")
    search_fields = ("name", "description", "eligibility")
    filter_horizontal = ("entrance_exams", "streams")


@admin.register(CourseStream)
class CourseStreamAdmin(admin.ModelAdmin):
    list_display = ("code",)


@admin.register(EntranceExam)
class EntranceExamAdmin(admin.ModelAdmin):
    list_display = ("name", "is_published", "last_verified_at")
    list_filter = ("is_published",)
    search_fields = ("name", "description")


@admin.register(CareerCourse)
class CareerCourseAdmin(admin.ModelAdmin):
    list_display = ("course", "career", "is_recommended")
    list_filter = ("is_recommended",)
    search_fields = ("course__name", "career__name")


@admin.register(CourseOffering)
class CourseOfferingAdmin(admin.ModelAdmin):
    list_display = ("course", "college", "last_verified_at")
    search_fields = ("course__name", "college__name")


@admin.register(CourseEligibility)
class CourseEligibilityAdmin(admin.ModelAdmin):
    list_display = (
        "course",
        "stream",
        "academic_year",
        "minimum_aggregate_percentage",
        "is_verified",
        "last_verified_at",
    )
    list_filter = ("is_verified", "stream", "academic_year")
    search_fields = ("course__name", "additional_requirements")
