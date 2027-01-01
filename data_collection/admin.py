from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from kombu.exceptions import OperationalError
from django.db.models import Count, Q

from .models import (
    CollectedDocument,
    CourseChangeHistory,
    DataSource,
    DataVerification,
    MonitoringJob,
    SourceVerificationLog,
    UpdateCandidate,
)
from .services import decide_candidate, enqueue_source_monitoring, verify_source_permission


REVIEW_ROLES = {"admin", "data_reviewer"}


class RestrictedReviewAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return self._can_review(request.user)

    def has_view_permission(self, request, obj=None):
        return self._can_review(request.user)

    def has_change_permission(self, request, obj=None):
        return self._can_review(request.user)

    def has_add_permission(self, request):
        return self._can_review(request.user)

    def has_delete_permission(self, request, obj=None):
        return False

    @staticmethod
    def _can_review(user):
        return user.is_superuser or (
            user.is_staff and user.role in REVIEW_ROLES
        )


@admin.register(DataSource)
class DataSourceAdmin(RestrictedReviewAdmin):
    list_display = (
        "name",
        "base_url",
        "permitted",
        "is_active",
        "interval_hours",
        "last_checked_at",
        "last_success_at",
    )
    list_filter = ("permitted", "is_active")
    search_fields = ("name", "base_url")
    readonly_fields = ("permission_confirmed_at", "last_checked_at", "last_success_at")
    actions = ("confirm_permission", "queue_source_check")

    @admin.action(description="Confirm source permission after review")
    def confirm_permission(self, request, queryset):
        reviewed = rejected = 0
        for source in queryset:
            try:
                verify_source_permission(
                    source.pk,
                    request.user,
                    permitted=True,
                    terms_url=source.terms_url,
                    notes=source.permission_notes,
                )
            except (PermissionDenied, ValidationError) as exc:
                rejected += 1
                self.message_user(request, f"{source.name}: {exc}", messages.ERROR)
            else:
                reviewed += 1
        if reviewed:
            self.message_user(
                request,
                f"Permission review recorded for {reviewed} source(s). "
                "Enable each source only after configuring its URLs and selectors.",
                messages.SUCCESS,
            )

    @admin.action(description="Queue an immediate check for selected sources")
    def queue_source_check(self, request, queryset):
        queued = rejected = 0
        for source in queryset:
            try:
                job = enqueue_source_monitoring(source.pk)
            except (PermissionDenied, ValidationError, OperationalError) as exc:
                rejected += 1
                self.message_user(request, f"{source.name}: {exc}", messages.ERROR)
            else:
                queued += int(job.status == MonitoringJob.Status.QUEUED)
        if queued:
            self.message_user(request, f"Queued {queued} monitoring job(s).", messages.SUCCESS)
        if rejected:
            self.message_user(
                request,
                f"{rejected} source(s) could not be queued. Check Redis and source permissions.",
                messages.WARNING,
            )


@admin.register(MonitoringJob)
class MonitoringJobAdmin(RestrictedReviewAdmin):
    change_list_template = "admin/data_collection/monitoringjob/change_list.html"
    list_display = (
        "source",
        "status",
        "pages_visited",
        "documents_collected",
        "candidates_created",
        "started_at",
        "finished_at",
    )
    list_filter = ("status", "source")
    search_fields = ("source__name", "error_summary")
    readonly_fields = tuple(field.name for field in MonitoringJob._meta.fields)

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        report = MonitoringJob.objects.aggregate(
            successful_checks=Count(
                "pk",
                filter=Q(status=MonitoringJob.Status.SUCCEEDED),
            ),
            failed_checks=Count(
                "pk",
                filter=Q(status=MonitoringJob.Status.FAILED),
            ),
        )
        report.update({
            "total_sources": DataSource.objects.count(),
            "new_courses_detected": UpdateCandidate.objects.filter(
                kind=UpdateCandidate.Kind.NEW_COURSE,
            ).count(),
            "changed_courses_detected": UpdateCandidate.objects.filter(
                kind=UpdateCandidate.Kind.COURSE_CHANGE,
            ).count(),
            "pending_approvals": UpdateCandidate.objects.filter(
                status=UpdateCandidate.Status.PENDING,
            ).count(),
            "approved_updates": UpdateCandidate.objects.filter(
                status=UpdateCandidate.Status.APPROVED,
            ).count(),
            "rejected_updates": UpdateCandidate.objects.filter(
                status=UpdateCandidate.Status.REJECTED,
            ).count(),
            "last_success": DataSource.objects.order_by(
                "-last_success_at",
            ).values_list("last_success_at", flat=True).first(),
        })
        return super().changelist_view(
            request,
            extra_context={**(extra_context or {}), "report": report},
        )


@admin.register(CollectedDocument)
class CollectedDocumentAdmin(RestrictedReviewAdmin):
    list_display = ("title", "source", "url", "content_type", "checked_at")
    list_filter = ("source", "content_type")
    search_fields = ("title", "url")
    readonly_fields = tuple(field.name for field in CollectedDocument._meta.fields)

    def has_add_permission(self, request):
        return False


@admin.register(UpdateCandidate)
class UpdateCandidateAdmin(RestrictedReviewAdmin):
    list_display = (
        "title",
        "kind",
        "status",
        "course",
        "source",
        "academic_year",
        "detected_at",
    )
    list_filter = ("status", "kind", "source", "academic_year")
    search_fields = ("title", "source_url", "course__name")
    readonly_fields = (
        "source",
        "document",
        "kind",
        "status",
        "source_url",
        "fingerprint",
        "detected_at",
        "reviewed_by",
        "reviewed_at",
    )
    actions = ("approve_candidates", "reject_candidates", "request_more_information")

    @admin.action(description="Approve selected course updates")
    def approve_candidates(self, request, queryset):
        self._review_selected(request, queryset, "approved")

    @admin.action(description="Reject selected updates")
    def reject_candidates(self, request, queryset):
        self._review_selected(request, queryset, "rejected")

    @admin.action(description="Request more information for selected updates")
    def request_more_information(self, request, queryset):
        self._review_selected(request, queryset, "needs_more_info")

    def _review_selected(self, request, queryset, decision):
        succeeded = failed = 0
        for candidate in queryset:
            try:
                decide_candidate(
                    candidate.pk,
                    request.user,
                    decision,
                    notes=candidate.review_notes,
                )
            except (PermissionDenied, ValidationError) as exc:
                failed += 1
                self.message_user(request, f"{candidate.title}: {exc}", messages.ERROR)
            else:
                succeeded += 1
        if succeeded:
            self.message_user(
                request,
                f"Recorded {succeeded} review decision(s) at {timezone.localtime():%Y-%m-%d %H:%M}.",
                messages.SUCCESS,
            )
        if failed:
            self.message_user(
                request,
                f"{failed} candidate(s) were not changed; review the reported errors.",
                messages.WARNING,
            )


@admin.register(CourseChangeHistory)
class CourseChangeHistoryAdmin(RestrictedReviewAdmin):
    list_display = ("course", "field_name", "academic_year", "approved_by", "approved_at")
    list_filter = ("field_name", "academic_year", "approved_at")
    search_fields = ("course__name", "source_url")
    readonly_fields = tuple(field.name for field in CourseChangeHistory._meta.fields)

    def has_add_permission(self, request):
        return False


@admin.register(DataVerification)
class DataVerificationAdmin(RestrictedReviewAdmin):
    list_display = ("candidate", "decision", "reviewer", "created_at")
    list_filter = ("decision", "created_at")
    search_fields = ("candidate__title", "notes")
    readonly_fields = tuple(field.name for field in DataVerification._meta.fields)

    def has_add_permission(self, request):
        return False


@admin.register(SourceVerificationLog)
class SourceVerificationLogAdmin(RestrictedReviewAdmin):
    list_display = ("source", "permitted", "reviewer", "checked_at")
    list_filter = ("permitted", "checked_at")
    search_fields = ("source__name", "terms_url", "notes")
    readonly_fields = tuple(field.name for field in SourceVerificationLog._meta.fields)

    def has_add_permission(self, request):
        return False
