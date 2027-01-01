from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class DataSource(models.Model):
    name = models.CharField(max_length=200, unique=True)
    base_url = models.URLField()
    start_urls = models.JSONField(default=list, blank=True)
    terms_url = models.URLField(blank=True)
    permission_notes = models.TextField(blank=True)
    permission_confirmed_at = models.DateTimeField(null=True, blank=True)
    permitted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)
    follow_links = models.BooleanField(default=False)
    link_selector = models.CharField(max_length=300, blank=True)
    extractor_config = models.JSONField(default=dict, blank=True)
    interval_hours = models.PositiveSmallIntegerField(
        default=24,
        validators=[MinValueValidator(1)],
    )
    request_delay_seconds = models.PositiveSmallIntegerField(
        default=2,
        validators=[MinValueValidator(1)],
    )
    max_pages_per_run = models.PositiveSmallIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
    )
    last_checked_at = models.DateTimeField(null=True, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def clean(self):
        super().clean()
        errors = {}
        try:
            base = urlsplit(self.base_url)
            base_port = base.port
        except ValueError:
            base = urlsplit("")
            base_port = -1
        if (
            base.scheme != "https"
            or not base.hostname
            or base.username
            or base.password
            or base_port not in (None, 443)
        ):
            errors["base_url"] = "Use an HTTPS URL without embedded credentials."

        if not isinstance(self.start_urls, list):
            errors["start_urls"] = "Enter a list of HTTPS URLs."
        else:
            for url in self.start_urls:
                try:
                    parsed = urlsplit(url) if isinstance(url, str) else None
                    parsed_port = parsed.port if parsed else None
                except ValueError:
                    parsed = None
                    parsed_port = -1
                if (
                    parsed is None
                    or parsed.scheme != "https"
                    or not parsed.hostname
                    or parsed.hostname.casefold() != (base.hostname or "").casefold()
                    or parsed.username
                    or parsed.password
                    or parsed_port not in (None, 443)
                ):
                    errors["start_urls"] = (
                        "Start URLs must use HTTPS and the configured source hostname."
                    )
                    break

        if not isinstance(self.extractor_config, dict):
            errors["extractor_config"] = "Extractor configuration must be a JSON object."
        if self.is_active and (
            not self.permitted or self.permission_confirmed_at is None
        ):
            errors["is_active"] = (
                "Review and confirm source permission before enabling collection."
            )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class MonitoringJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        BLOCKED = "blocked", "Blocked"

    source = models.ForeignKey(
        DataSource,
        on_delete=models.PROTECT,
        related_name="monitoring_jobs",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.QUEUED,
    )
    celery_task_id = models.CharField(max_length=100, blank=True)
    pages_visited = models.PositiveIntegerField(default=0)
    documents_collected = models.PositiveIntegerField(default=0)
    candidates_created = models.PositiveIntegerField(default=0)
    error_summary = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("status", "created_at"), name="monitor_job_status_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("source",),
                condition=Q(status__in=("queued", "running")),
                name="one_active_monitor_job_per_source",
            ),
        ]

    def __str__(self):
        return f"{self.source.name}: {self.get_status_display()}"


class CollectedDocument(models.Model):
    source = models.ForeignKey(
        DataSource,
        on_delete=models.PROTECT,
        related_name="documents",
    )
    url = models.URLField(max_length=1000)
    title = models.CharField(max_length=500, blank=True)
    content_type = models.CharField(max_length=150, blank=True)
    content_sha256 = models.CharField(max_length=64)
    etag = models.CharField(max_length=500, blank=True)
    last_modified = models.CharField(max_length=200, blank=True)
    checked_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-checked_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("source", "url"),
                name="unique_collected_document_per_source",
            ),
        ]
        indexes = [
            models.Index(fields=("source", "checked_at"), name="collected_doc_checked_idx"),
        ]

    def __str__(self):
        return self.title or self.url


class UpdateCandidate(models.Model):
    class Kind(models.TextChoices):
        NEW_COURSE = "new_course", "New course"
        COURSE_CHANGE = "course_change", "Course change"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        NEEDS_MORE_INFO = "needs_more_info", "Needs more information"

    source = models.ForeignKey(
        DataSource,
        on_delete=models.PROTECT,
        related_name="update_candidates",
    )
    document = models.ForeignKey(
        CollectedDocument,
        on_delete=models.PROTECT,
        related_name="update_candidates",
    )
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="update_candidates",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    title = models.CharField(max_length=300)
    source_url = models.URLField(max_length=1000)
    academic_year = models.CharField(max_length=9, blank=True)
    proposed_data = models.JSONField(default=dict)
    old_values = models.JSONField(default=dict, blank=True)
    fingerprint = models.CharField(max_length=64, unique=True)
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_education_updates",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    detected_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("status", "-detected_at")
        indexes = [
            models.Index(fields=("status", "detected_at"), name="candidate_status_detected_idx"),
            models.Index(fields=("kind", "academic_year"), name="candidate_kind_year_idx"),
        ]

    def __str__(self):
        return self.title


class CourseChangeHistory(models.Model):
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        related_name="change_history",
    )
    candidate = models.ForeignKey(
        UpdateCandidate,
        on_delete=models.PROTECT,
        related_name="course_change_history",
    )
    field_name = models.CharField(max_length=100)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    source_url = models.URLField(max_length=1000)
    academic_year = models.CharField(max_length=9, blank=True)
    detected_at = models.DateTimeField(default=timezone.now)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="approved_course_changes",
    )
    approved_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-approved_at",)
        indexes = [
            models.Index(fields=("course", "approved_at"), name="course_history_approved_idx"),
        ]

    def __str__(self):
        return f"{self.course.name}: {self.field_name}"


class DataVerification(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        NEEDS_MORE_INFO = "needs_more_info", "Needs more information"

    candidate = models.ForeignKey(
        UpdateCandidate,
        on_delete=models.PROTECT,
        related_name="verifications",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="education_data_verifications",
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.candidate}: {self.get_decision_display()}"


class SourceVerificationLog(models.Model):
    source = models.ForeignKey(
        DataSource,
        on_delete=models.PROTECT,
        related_name="verification_logs",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="source_verification_logs",
    )
    permitted = models.BooleanField()
    terms_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)
    checked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-checked_at",)

    def __str__(self):
        return f"{self.source.name} permission review at {self.checked_at:%Y-%m-%d}"
