from datetime import date

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from courses.models import Course, CourseStream, EntranceExam


class SeedIndianCoursesTests(TestCase):
    def test_command_adds_reviewable_job_paths_and_is_idempotent(self):
        call_command("seed_indian_courses")
        first_count = Course.objects.count()

        call_command("seed_indian_courses")

        self.assertGreaterEqual(first_count, 120)
        self.assertEqual(Course.objects.count(), first_count)
        self.assertFalse(Course.objects.filter(is_published=True).exists())
        self.assertEqual(
            Course.objects.filter(
                verification_status=Course.VerificationStatus.NEEDS_REVIEW,
                is_published=False,
            ).count(),
            first_count,
        )
        self.assertFalse(Course.objects.filter(career_opportunities=[]).exists())
        self.assertFalse(Course.objects.filter(information_source="").exists())
        self.assertFalse(Course.objects.filter(streams__isnull=True).exists())
        self.assertEqual(CourseStream.objects.count(), 4)
        self.assertTrue(Course.objects.filter(
            name="B.Sc. Physics",
            streams__code=CourseStream.Code.SCIENCE,
        ).exists())
        self.assertTrue(Course.objects.filter(
            name="B.Com. Accounting and Finance",
            streams__code=CourseStream.Code.COMMERCE,
        ).exists())
        self.assertTrue(Course.objects.filter(
            name="B.A. History",
            streams__code=CourseStream.Code.HUMANITIES,
        ).exists())
        self.assertFalse(Course.objects.filter(
            name="B.A. Political Science",
            streams__code=CourseStream.Code.SCIENCE,
        ).exists())


class CourseCatalogApiTests(APITestCase):
    def setUp(self):
        self.science = CourseStream.objects.create(code=CourseStream.Code.SCIENCE)
        self.first = Course.objects.create(
            name="Applied Engineering",
            duration="4 years",
            approximate_fee_min=5000,
            approximate_fee_max=10000,
            information_source="https://example.org/engineering",
            last_verified_at=date(2026, 12, 1),
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
        )
        self.first.streams.add(self.science)
        self.second = Course.objects.create(
            name="Engineering Design",
            duration="3 years",
            information_source="https://example.org/design",
            last_verified_at=date(2026, 12, 1),
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
        )
        Course.objects.create(name="Private Engineering", is_published=False)
        Course.objects.create(
            name="Unverified Engineering",
            is_published=True,
            verification_status=Course.VerificationStatus.NEEDS_REVIEW,
        )

    def test_search_filters_published_courses_by_stream_and_fee(self):
        response = self.client.get(
            reverse("course-list-api"),
            {
                "q": "engineering",
                "stream": CourseStream.Code.SCIENCE,
                "max_fee": "12000",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.first.pk])

    def test_course_comparison_preserves_requested_order_and_hides_unpublished(self):
        response = self.client.get(
            reverse("course-compare-api"),
            {"ids": f"{self.second.pk},{self.first.pk}"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data],
            [self.second.pk, self.first.pk],
        )

    def test_course_comparison_requires_two_published_courses(self):
        response = self.client.get(
            reverse("course-compare-api"),
            {"ids": str(self.first.pk)},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unverified_published_course_is_not_public(self):
        response = self.client.get(
            reverse("course-list-api"),
            {"q": "Unverified Engineering"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 0)

    def test_only_published_entrance_exams_are_returned(self):
        published = EntranceExam.objects.create(
            name="Published exam",
            is_published=True,
            information_source="https://example.org/exam",
            last_verified_at=date(2026, 12, 1),
        )
        unpublished = EntranceExam.objects.create(
            name="Unpublished exam",
            is_published=False,
        )
        self.first.entrance_exams.add(published, unpublished)

        response = self.client.get(reverse("course-list-api"), {"q": "Applied"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [exam["name"] for exam in response.data["results"][0]["entrance_exams"]],
            ["Published exam"],
        )
