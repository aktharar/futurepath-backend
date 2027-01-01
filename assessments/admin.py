from django.contrib import admin

from .models import (
    Assessment,
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentQuestion,
)


class AssessmentQuestionInline(admin.TabularInline):
    model = AssessmentQuestion
    extra = 0


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("name", "version", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    inlines = (AssessmentQuestionInline,)


@admin.register(AssessmentQuestion)
class AssessmentQuestionAdmin(admin.ModelAdmin):
    list_display = ("assessment", "order", "question_type", "is_required")
    list_filter = ("assessment", "question_type", "is_required")
    search_fields = ("assessment__name", "prompt")


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = ("student", "assessment", "status", "started_at", "submitted_at")
    list_filter = ("status", "assessment")
    search_fields = ("student__user__email", "assessment__name")
    readonly_fields = tuple(field.name for field in AssessmentAttempt._meta.fields)
    ordering = ("-started_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AssessmentAnswer)
class AssessmentAnswerAdmin(admin.ModelAdmin):
    list_display = ("attempt", "question", "updated_at")
    search_fields = ("attempt__student__user__email", "question__prompt")
    readonly_fields = tuple(field.name for field in AssessmentAnswer._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser and request.method == "GET"

    def has_delete_permission(self, request, obj=None):
        return False
