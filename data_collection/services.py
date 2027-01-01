from urllib.parse import urlsplit

from celery.exceptions import OperationalError
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from courses.models import Course, CourseStream
from notifications.models import Notification
from students.models import SavedItem

from .models import (
    CourseChangeHistory,
    DataSource,
    DataVerification,
    MonitoringJob,
    UpdateCandidate,
)


REVIEWER_ROLES = {"admin", "data_reviewer"}
COURSE_FIELD_NAMES = {
    "name",
    "description",
    "eligibility",
    "duration",
    "approximate_fee_min",
    "approximate_fee_max",
    "streams",
}


def _require_reviewer(user):
    if not user.is_authenticated or not (
        user.is_superuser
        or (user.is_staff and user.role in REVIEWER_ROLES)
    ):
        raise PermissionDenied("A staff administrator or data reviewer is required.")


def _validate_source_url(candidate):
    candidate_host = urlsplit(candidate.source_url)
    source_host = urlsplit(candidate.source.base_url)
    if (
        candidate_host.scheme != "https"
        or not candidate_host.hostname
        or candidate_host.hostname.casefold() != source_host.hostname.casefold()
    ):
        raise ValidationError("The candidate URL must be HTTPS on its configured source host.")


def _serialisable(value):
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _prepare_course_values(payload):
    from .collectors import validate_candidate_payload

    cleaned = validate_candidate_payload(payload)
    stream_codes = cleaned.pop("streams", None)
    streams = None
    if stream_codes is not None:
        streams = list(CourseStream.objects.filter(code__in=stream_codes))
        if len(streams) != len(stream_codes):
            raise ValidationError("One or more selected course streams are unavailable.")
    return cleaned, streams


def _apply_course_candidate(candidate, reviewer):
    _validate_source_url(candidate)
    values, streams = _prepare_course_values(candidate.proposed_data)
    if set(values) - COURSE_FIELD_NAMES:
        raise ValidationError("The candidate contains fields that cannot be applied to a course.")

    course = candidate.course
    is_new = course is None
    if is_new and candidate.kind != UpdateCandidate.Kind.NEW_COURSE:
        raise ValidationError("Link this course-change candidate to the existing course first.")
    if is_new:
        course = Course(name=values.pop("name"))
        for field, value in values.items():
            setattr(course, field, value)
        course.information_source = candidate.source_url
        course.last_verified_at = timezone.localdate()
        course.verification_status = Course.VerificationStatus.VERIFIED
        course.is_published = True
        course.full_clean()
        course.save()
        change_values = {
            "name": (None, course.name),
            **{
                field: (None, _serialisable(value))
                for field, value in values.items()
            },
        }
    else:
        change_values = {}
        next_minimum = values.get("approximate_fee_min", course.approximate_fee_min)
        next_maximum = values.get("approximate_fee_max", course.approximate_fee_max)
        if (
            next_minimum is not None
            and next_maximum is not None
            and next_maximum < next_minimum
        ):
            raise ValidationError(
                "Maximum course fee must not be below the existing or proposed minimum."
            )
        if "name" in values and values["name"] != course.name:
            change_values["name"] = (course.name, values["name"])
            course.name = values["name"]
        for field, value in values.items():
            if field == "name":
                continue
            old_value = getattr(course, field)
            if old_value != value:
                change_values[field] = (
                    _serialisable(old_value),
                    _serialisable(value),
                )
                setattr(course, field, value)
        if streams is not None:
            old_streams = sorted(course.streams.values_list("code", flat=True))
            new_streams = sorted(stream.code for stream in streams)
            if old_streams != new_streams:
                change_values["streams"] = (old_streams, new_streams)
        course.information_source = candidate.source_url
        course.last_verified_at = timezone.localdate()
        course.verification_status = Course.VerificationStatus.VERIFIED
        course.is_published = True
        course.full_clean()
        course.save()
        if streams is not None:
            course.streams.set(streams)

    if is_new and streams is not None:
        course.streams.set(streams)

    approved_at = timezone.now()
    CourseChangeHistory.objects.bulk_create([
        CourseChangeHistory(
            course=course,
            candidate=candidate,
            field_name=field,
            old_value=old_value,
            new_value=new_value,
            source_url=candidate.source_url,
            academic_year=candidate.academic_year,
            approved_by=reviewer,
            approved_at=approved_at,
            detected_at=candidate.detected_at,
        )
        for field, (old_value, new_value) in change_values.items()
    ])

    candidate.course = course
    if not is_new and change_values:
        _notify_saved_students(course, candidate.source_url)
    return course


def _notify_saved_students(course, source_url):
    content_type = ContentType.objects.get_for_model(Course)
    saved_items = SavedItem.objects.filter(
        content_type=content_type,
        object_id=course.pk,
    ).select_related("student__user")
    for saved_item in saved_items:
        Notification.objects.create(
            recipient=saved_item.student.user,
            title=f"Saved course updated: {course.name}",
            message=(
                f"Verified information for a course you saved has changed. "
                f"Review the course details and source: {source_url}"
            ),
        )


@transaction.atomic
def decide_candidate(candidate_id, reviewer, decision, notes=""):
    _require_reviewer(reviewer)
    candidate = (
        UpdateCandidate.objects.select_for_update()
        .select_related("source", "course")
        .get(pk=candidate_id)
    )
    if candidate.status != UpdateCandidate.Status.PENDING:
        raise ValidationError("Only pending candidates can be reviewed.")

    if decision == DataVerification.Decision.APPROVED:
        if candidate.kind not in {
            UpdateCandidate.Kind.NEW_COURSE,
            UpdateCandidate.Kind.COURSE_CHANGE,
        }:
            raise ValidationError("This candidate type does not have an approval handler.")
        _apply_course_candidate(candidate, reviewer)
        candidate.status = UpdateCandidate.Status.APPROVED
    elif decision == DataVerification.Decision.REJECTED:
        candidate.status = UpdateCandidate.Status.REJECTED
    elif decision == DataVerification.Decision.NEEDS_MORE_INFO:
        candidate.status = UpdateCandidate.Status.NEEDS_MORE_INFO
    else:
        raise ValidationError("Select a supported review decision.")

    candidate.reviewed_by = reviewer
    candidate.reviewed_at = timezone.now()
    candidate.review_notes = notes
    candidate.save(update_fields=(
        "course",
        "status",
        "reviewed_by",
        "reviewed_at",
        "review_notes",
    ))
    DataVerification.objects.create(
        candidate=candidate,
        reviewer=reviewer,
        decision=decision,
        notes=notes,
    )
    return candidate


def verify_source_permission(source_id, reviewer, permitted, terms_url="", notes=""):
    _require_reviewer(reviewer)
    if permitted and not (terms_url.strip() or notes.strip()):
        raise ValidationError(
            "Record a terms/policy URL or notes describing the permission review."
        )
    with transaction.atomic():
        source = DataSource.objects.select_for_update().get(pk=source_id)
        source.permitted = permitted
        source.permission_confirmed_at = timezone.now() if permitted else None
        source.terms_url = terms_url.strip()
        source.permission_notes = notes.strip()
        if not permitted:
            source.is_active = False
        source.save()
        from .models import SourceVerificationLog

        SourceVerificationLog.objects.create(
            source=source,
            reviewer=reviewer,
            permitted=permitted,
            terms_url=source.terms_url,
            notes=source.permission_notes,
        )
    return source


def enqueue_source_monitoring(source_id):
    with transaction.atomic():
        source = DataSource.objects.select_for_update().get(pk=source_id)
        if (
            not source.is_active
            or not source.permitted
            or source.permission_confirmed_at is None
        ):
            raise ValidationError("Only active sources with confirmed permission can be checked.")
        active_job = MonitoringJob.objects.filter(
            source=source,
            status__in=(MonitoringJob.Status.QUEUED, MonitoringJob.Status.RUNNING),
        ).first()
        if active_job:
            return active_job
        job = MonitoringJob.objects.create(source=source)

    from .tasks import monitor_source

    try:
        result = monitor_source.delay(job.pk)
    except OperationalError as exc:
        job.status = MonitoringJob.Status.FAILED
        job.error_summary = f"Unable to enqueue Celery task: {exc}"
        job.finished_at = timezone.now()
        job.save(update_fields=("status", "error_summary", "finished_at"))
        raise
    job.celery_task_id = result.id or ""
    job.save(update_fields=("celery_task_id",))
    return job
