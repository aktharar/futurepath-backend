from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User

from .models import StudentInterest, StudentProfile, StudentSubjectMark


class StudentProfileApiTests(APITestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            email="student@example.com",
            password="StrongPassphrase!2040",
        )
        self.client.force_authenticate(self.student)
        self.url = reverse("student-profile")

    def test_get_creates_and_returns_only_the_authenticated_students_profile(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user_email"], self.student.email)
        self.assertEqual(response.data["stream"], StudentProfile.Stream.UNDECIDED)
        self.assertTrue(
            StudentProfile.objects.filter(user=self.student).exists()
        )

    def test_patch_updates_academic_details_marks_and_interests(self):
        response = self.client.patch(
            self.url,
            {
                "academic_year": "2026-2027",
                "board": "Kerala DHSE",
                "stream": StudentProfile.Stream.SCIENCE,
                "subjects": ["Physics", "Chemistry"],
                "subject_marks": [
                    {
                        "subject": "Physics",
                        "marks_obtained": "92.50",
                        "max_marks": "100.00",
                    }
                ],
                "interests": [
                    {"interest": "Robotics", "priority": 5},
                    {"interest": "Environment", "priority": 2},
                ],
                "career_preferences": ["Engineering", "Research"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["academic_year"], "2026-2027")
        self.assertEqual(response.data["subject_marks"][0]["subject"], "Physics")
        self.assertEqual(StudentSubjectMark.objects.count(), 1)
        self.assertEqual(StudentInterest.objects.count(), 2)

    def test_invalid_marks_do_not_partially_update_profile(self):
        response = self.client.patch(
            self.url,
            {
                "academic_year": "2026-2027",
                "subject_marks": [
                    {
                        "subject": "Physics",
                        "marks_obtained": "101",
                        "max_marks": "100",
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(StudentProfile.objects.get(user=self.student).academic_year, "")
        self.assertEqual(StudentSubjectMark.objects.count(), 0)

    def test_non_student_cannot_access_student_profile_endpoint(self):
        counsellor = User.objects.create_user(
            email="counsellor@example.com",
            password="StrongPassphrase!2040",
            role=User.Role.COUNSELLOR,
        )
        self.client.force_authenticate(counsellor)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(StudentProfile.objects.filter(user=counsellor).exists())
