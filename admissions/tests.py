from datetime import date
from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from colleges.models import College
from courses.models import (
    Course,
    CourseEligibility,
    CourseOffering,
    CourseStream,
    EntranceExam,
)
from students.models import StudentProfile, StudentSubjectMark

from .models import Admission


class AdmissionCatalogApiTests(APITestCase):
    def setUp(self):
        self.college = College.objects.create(
            name="Test College",
            district="Ernakulam",
            is_published=True,
        )
        self.course = Course.objects.create(
            name="Test Course",
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
            information_source="https://example.org/course",
            last_verified_at=date(2026, 12, 1),
        )
        self.offering = CourseOffering.objects.create(
            college=self.college,
            course=self.course,
        )
        self.exam = EntranceExam.objects.create(
            name="Test Entrance Exam",
            is_published=True,
            information_source="https://example.org/exam",
            last_verified_at=date(2026, 12, 1),
        )
        self.admission = Admission.objects.create(
            offering=self.offering,
            title="Regular admission",
            academic_year="2026-2027",
            opening_date=date(2026, 5, 1),
            application_deadline=date(2026, 6, 30),
            entrance_exam=self.exam,
            application_url="https://example.org/apply",
            information_source="https://example.org/admission",
            last_verified_at=date(2026, 12, 1),
            verification_status=Admission.VerificationStatus.VERIFIED,
            is_published=True,
        )
        Admission.objects.create(
            offering=self.offering,
            title="Unreviewed admission",
            academic_year="2026-2027",
            information_source="https://example.org/draft",
            verification_status=Admission.VerificationStatus.NEEDS_REVIEW,
            is_published=True,
        )

    def test_public_admission_list_returns_only_verified_records(self):
        response = self.client.get(
            reverse("admission-list-api"),
            {"academic_year": "2026-2027"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["title"],
            self.admission.title,
        )
        self.assertEqual(
            response.data["results"][0]["entrance_exam_name"],
            self.exam.name,
        )

    def test_entrance_exam_api_requires_publication_and_verification_date(self):
        EntranceExam.objects.create(
            name="Unverified exam",
            is_published=True,
            information_source="https://example.org/unverified-exam",
        )

        response = self.client.get(reverse("entrance-exam-list-api"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["name"], self.exam.name)


class CourseEligibilityApiTests(APITestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email="student@example.com",
            password="StrongPassphrase!2040",
        )
        self.profile = StudentProfile.objects.create(
            user=self.student,
            stream=StudentProfile.Stream.SCIENCE,
            academic_year="2026-2027",
        )
        self.client.force_authenticate(self.student)
        self.course = Course.objects.create(
            name="Verified Science Course",
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
            information_source="https://example.org/science-course",
            last_verified_at=date(2026, 12, 1),
        )
        self.stream = CourseStream.objects.create(
            code=CourseStream.Code.SCIENCE,
        )
        self.rule = CourseEligibility.objects.create(
            course=self.course,
            stream=self.stream,
            academic_year="2026-2027",
            required_subjects=["Mathematics", "Physics"],
            minimum_aggregate_percentage=Decimal("70.00"),
            information_source="https://example.org/verified-eligibility",
            last_verified_at=date(2026, 12, 1),
            is_verified=True,
        )
        StudentSubjectMark.objects.create(
            student=self.profile,
            subject="Mathematics",
            marks_obtained=Decimal("80.00"),
            max_marks=Decimal("100.00"),
        )
        self.physics_mark = StudentSubjectMark.objects.create(
            student=self.profile,
            subject="Physics",
            marks_obtained=Decimal("80.00"),
            max_marks=Decimal("100.00"),
        )
        self.url = reverse(
            "course-eligibility-check",
            kwargs={"course_id": self.course.pk},
        )

    def test_check_uses_verified_rules_and_student_marks(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "eligible")
        self.assertEqual(
            response.data["information_source"],
            self.rule.information_source,
        )
        self.assertEqual(
            str(response.data["calculated_aggregate_percentage"]),
            "80.00",
        )

    def test_below_threshold_is_reported_as_not_eligible(self):
        self.physics_mark.marks_obtained = Decimal("50.00")
        self.physics_mark.save()

        response = self.client.get(self.url)

        self.assertEqual(response.data["status"], "not_eligible")
        self.assertEqual(
            str(response.data["calculated_aggregate_percentage"]),
            "65.00",
        )

    def test_missing_required_marks_are_not_guessed(self):
        StudentSubjectMark.objects.filter(
            student=self.profile,
            subject="Mathematics",
        ).delete()

        response = self.client.get(self.url)

        self.assertEqual(response.data["status"], "insufficient_data")

    def test_unverified_rules_are_not_used_for_eligibility(self):
        self.rule.is_verified = False
        self.rule.last_verified_at = None
        self.rule.save()

        response = self.client.get(self.url)

        self.assertEqual(response.data["status"], "not_assessed")
        self.assertIsNone(response.data["information_source"])

    def test_non_student_cannot_check_eligibility(self):
        counsellor = User.objects.create_user(
            email="counsellor@example.com",
            password="StrongPassphrase!2040",
            role=User.Role.COUNSELLOR,
        )
        self.client.force_authenticate(counsellor)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
