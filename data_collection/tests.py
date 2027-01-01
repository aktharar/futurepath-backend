from datetime import timedelta
from unittest.mock import Mock, patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from courses.models import Course
from students.models import SavedItem, StudentProfile

from .collectors import collect_source
from .models import (
    CollectedDocument,
    DataSource,
    DataVerification,
    MonitoringJob,
    SourceVerificationLog,
    UpdateCandidate,
)
from .services import decide_candidate, enqueue_source_monitoring, verify_source_permission
from .tasks import monitor_source


class FakeResponse:
    def __init__(self, status_code, content=b"", headers=None):
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}

    def iter_content(self, chunk_size):
        if self.content:
            yield self.content

    def close(self):
        return None


class SourceConfigurationTests(TestCase):
    def test_initial_official_sources_are_disabled_until_reviewed(self):
        sources = DataSource.objects.all()
        self.assertEqual(sources.count(), 6)
        self.assertFalse(sources.filter(is_active=True).exists())
        self.assertFalse(sources.filter(permitted=True).exists())

    def test_active_source_requires_permission_review(self):
        source = DataSource(
            name="Unreviewed source",
            base_url="https://example.org/",
            is_active=True,
        )

        with self.assertRaises(ValidationError):
            source.save()

    def test_permission_review_is_audited_and_denial_disables_source(self):
        reviewer = User.objects.create_user(
            email="reviewer@example.org",
            password="strong-test-password",
            role=User.Role.DATA_REVIEWER,
            is_staff=True,
        )
        source = DataSource.objects.create(
            name="Reviewed source",
            base_url="https://example.org/",
        )

        verify_source_permission(
            source.pk,
            reviewer,
            permitted=True,
            terms_url="https://example.org/terms",
            notes="Reviewed source terms.",
        )
        source.refresh_from_db()
        self.assertTrue(source.permitted)
        self.assertIsNotNone(source.permission_confirmed_at)
        self.assertEqual(SourceVerificationLog.objects.count(), 1)

        source.is_active = True
        source.save()
        verify_source_permission(source.pk, reviewer, permitted=False)
        source.refresh_from_db()
        self.assertFalse(source.is_active)
        self.assertFalse(source.permitted)
        self.assertEqual(SourceVerificationLog.objects.count(), 2)

    def test_student_cannot_confirm_source_permission(self):
        student = User.objects.create_user(
            email="student@example.org",
            password="strong-test-password",
        )
        source = DataSource.objects.create(
            name="Restricted source",
            base_url="https://example.org/",
        )

        with self.assertRaises(PermissionDenied):
            verify_source_permission(source.pk, student, permitted=True)

    def test_permission_cannot_be_confirmed_without_review_evidence(self):
        reviewer = User.objects.create_user(
            email="reviewer@example.org",
            password="strong-test-password",
            role=User.Role.DATA_REVIEWER,
            is_staff=True,
        )
        source = DataSource.objects.create(
            name="Evidence required source",
            base_url="https://example.org/",
        )

        with self.assertRaises(ValidationError):
            verify_source_permission(source.pk, reviewer, permitted=True)


class CourseCollectionTests(TestCase):
    def test_collection_obeys_robots_and_stages_course_without_publishing(self):
        source = DataSource.objects.create(
            name="Test official source",
            base_url="https://example.org/",
            start_urls=["https://example.org/courses"],
            permitted=True,
            permission_confirmed_at=timezone.now(),
            is_active=True,
        )
        job = MonitoringJob.objects.create(source=source)
        robots = FakeResponse(
            200,
            b"User-agent: *\nAllow: /",
            {"Content-Type": "text/plain"},
        )
        html = FakeResponse(
            200,
            (
                b"<html><title>Courses</title><body>"
                b"<h1>B.Sc. Physics</h1><p>Duration: 3 years</p>"
                b"<p>Eligibility: Plus Two with Physics</p>"
                b"</body></html>"
            ),
            {"Content-Type": "text/html; charset=utf-8", "ETag": '"v1"'},
        )

        with (
            patch("data_collection.collectors._check_public_dns"),
            patch("data_collection.collectors.time.sleep"),
            patch("data_collection.collectors.requests.get", side_effect=(robots, html)),
        ):
            metrics = collect_source(job)

        candidate = UpdateCandidate.objects.get()
        self.assertEqual(metrics["pages_visited"], 1)
        self.assertEqual(metrics["candidates_created"], 1)
        self.assertEqual(candidate.proposed_data["name"], "B.Sc. Physics")
        self.assertEqual(candidate.proposed_data["duration"], "3 years")
        self.assertEqual(candidate.proposed_data["eligibility"], "Plus Two with Physics")
        self.assertEqual(candidate.status, UpdateCandidate.Status.PENDING)
        self.assertFalse(Course.objects.exists())

    def test_denied_by_robots_is_not_collected(self):
        source = DataSource.objects.create(
            name="Restricted robots source",
            base_url="https://example.org/",
            start_urls=["https://example.org/private"],
        )
        job = MonitoringJob.objects.create(source=source)
        robots = FakeResponse(
            200,
            b"User-agent: *\nDisallow: /private",
            {"Content-Type": "text/plain"},
        )
        with (
            patch("data_collection.collectors._check_public_dns"),
            patch("data_collection.collectors.time.sleep"),
            patch("data_collection.collectors.requests.get", return_value=robots) as request,
        ):
            from .collectors import _fetch_document, PolicyBlocked

            with self.assertRaises(PolicyBlocked):
                _fetch_document(
                    "https://example.org/private",
                    source,
                    "example.org",
                    {},
                )
        self.assertEqual(request.call_count, 1)
        self.assertFalse(CollectedDocument.objects.exists())

    def test_celery_task_records_success_and_last_success_time(self):
        source = DataSource.objects.create(
            name="Task source",
            base_url="https://example.org/",
            permitted=True,
            permission_confirmed_at=timezone.now(),
            is_active=True,
        )
        job = MonitoringJob.objects.create(source=source)

        with patch(
            "data_collection.tasks.collect_source",
            return_value={
                "pages_visited": 1,
                "documents_collected": 1,
                "candidates_created": 1,
            },
        ):
            result = monitor_source.apply(args=(job.pk,), throw=True)

        self.assertTrue(result.successful())
        job.refresh_from_db()
        source.refresh_from_db()
        self.assertEqual(job.status, MonitoringJob.Status.SUCCEEDED)
        self.assertEqual(job.candidates_created, 1)
        self.assertIsNotNone(source.last_checked_at)
        self.assertIsNotNone(source.last_success_at)

    def test_manual_queue_is_deduplicated_and_requires_active_permission(self):
        source = DataSource.objects.create(
            name="Queueable source",
            base_url="https://example.org/",
            permitted=True,
            permission_confirmed_at=timezone.now(),
            is_active=True,
        )
        task_result = Mock(id="task-id")

        with patch("data_collection.tasks.monitor_source.delay", return_value=task_result) as delay:
            first = enqueue_source_monitoring(source.pk)
            second = enqueue_source_monitoring(source.pk)

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(first.status, MonitoringJob.Status.QUEUED)
        self.assertEqual(first.celery_task_id, "task-id")
        delay.assert_called_once_with(first.pk)

        source.is_active = False
        source.save()
        with self.assertRaises(ValidationError):
            enqueue_source_monitoring(source.pk)


class CourseApprovalTests(TestCase):
    def setUp(self):
        self.reviewer = User.objects.create_user(
            email="reviewer@example.org",
            password="strong-test-password",
            role=User.Role.DATA_REVIEWER,
            is_staff=True,
        )
        self.student_user = User.objects.create_user(
            email="student@example.org",
            password="strong-test-password",
        )
        self.student = StudentProfile.objects.create(user=self.student_user)
        self.source = DataSource.objects.create(
            name="Approval source",
            base_url="https://example.org/",
        )
        self.document = CollectedDocument.objects.create(
            source=self.source,
            url="https://example.org/courses",
            title="Courses",
            content_sha256="a" * 64,
        )

    def _candidate(self, name, data, kind=UpdateCandidate.Kind.NEW_COURSE, course=None):
        return UpdateCandidate.objects.create(
            source=self.source,
            document=self.document,
            course=course,
            kind=kind,
            title=name,
            source_url="https://example.org/courses",
            proposed_data=data,
            fingerprint=(name + str(UpdateCandidate.objects.count())).ljust(64, "0")[:64],
        )

    def test_approval_creates_a_verified_course_and_audit_record(self):
        candidate = self._candidate(
            "B.Sc. Physics",
            {
                "name": "B.Sc. Physics",
                "duration": "3 years",
                "eligibility": "Plus Two with Physics",
            },
        )

        decide_candidate(
            candidate.pk,
            self.reviewer,
            DataVerification.Decision.APPROVED,
            notes="Checked against official notice.",
        )

        course = Course.objects.get(name="B.Sc. Physics")
        self.assertTrue(course.is_published)
        self.assertEqual(course.verification_status, Course.VerificationStatus.VERIFIED)
        self.assertEqual(course.information_source, candidate.source_url)
        self.assertEqual(course.change_history.count(), 3)
        self.assertEqual(candidate.verifications.get().decision, "approved")

        self.client.force_login(self.student_user)
        listing = self.client.get(reverse("courses"))
        detail = self.client.get(reverse("course_detail", args=(course.pk,)))

        self.assertContains(listing, "B.Sc. Physics")
        self.assertContains(detail, "Plus Two with Physics")
        self.assertContains(detail, candidate.source_url)

    def test_course_update_notifies_students_who_saved_it(self):
        course = Course.objects.create(
            name="B.Sc. Physics",
            duration="3 years",
            information_source="https://example.org/old",
            last_verified_at=timezone.localdate() - timedelta(days=5),
            verification_status=Course.VerificationStatus.VERIFIED,
            is_published=True,
        )
        SavedItem.objects.create(student=self.student, item=course)
        candidate = self._candidate(
            "B.Sc. Physics update",
            {"name": "B.Sc. Physics", "duration": "4 years"},
            kind=UpdateCandidate.Kind.COURSE_CHANGE,
            course=course,
        )

        decide_candidate(
            candidate.pk,
            self.reviewer,
            DataVerification.Decision.APPROVED,
        )

        course.refresh_from_db()
        self.assertEqual(course.duration, "4 years")
        self.assertEqual(self.student_user.notifications.count(), 1)
        self.assertIn("https://example.org/courses", self.student_user.notifications.get().message)
        self.assertEqual(course.change_history.count(), 1)

    def test_unstructured_fee_text_cannot_be_silently_approved(self):
        candidate = self._candidate(
            "B.Sc. Chemistry",
            {"name": "B.Sc. Chemistry", "fee_details": "Fees: INR 20,000"},
        )

        with self.assertRaises(ValidationError):
            decide_candidate(
                candidate.pk,
                self.reviewer,
                DataVerification.Decision.APPROVED,
            )

        candidate.refresh_from_db()
        self.assertEqual(candidate.status, UpdateCandidate.Status.PENDING)
        self.assertFalse(Course.objects.filter(name="B.Sc. Chemistry").exists())


class MonitoringAdminReportTests(TestCase):
    def test_staff_admin_can_view_monitoring_report(self):
        admin_user = User.objects.create_superuser(
            email="admin@example.org",
            password="strong-test-password",
        )
        DataSource.objects.create(
            name="Report source",
            base_url="https://example.org/",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:data_collection_monitoringjob_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Education data monitoring report")
        self.assertContains(response, "Last successful monitoring")
