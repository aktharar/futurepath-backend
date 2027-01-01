import os
import tempfile
from datetime import date

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook
from rest_framework import status
from rest_framework.test import APITestCase

from colleges.models import College
from courses.models import Course, CourseOffering


class ImportAisheCollegesTests(TestCase):
    def test_import_upserts_records_and_keeps_user_admission_notes(self):
        existing = College.objects.create(
            aishe_code="C-100",
            name="Old college name",
            state="Old state",
            admission_details="Locally maintained admission notes",
        )
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(["ALL COLLEGE"])
        worksheet.append(["(As on Date: 14-12-2026 13:1:10)"])
        worksheet.append([
            "Aishe Code",
            "Name",
            "State",
            "District",
            "Website",
            "Year Of Establishment",
            "Location",
            "College Type",
            "Manegement",
            "University Aishe Code",
            "University Name",
            "University Type",
        ])
        worksheet.append([
            "C-100",
            "Updated college name",
            "Kerala",
            "Ernakulam",
            "WWW.EXAMPLE.EDU",
            "2005",
            "Urban",
            "Affiliated College",
            "Private Aided",
            "U-001",
            "Example University",
            "State Public University",
        ])
        worksheet.append([
            "C-200",
            "Another college",
            "Karnataka",
            "Mysuru",
            "javascript:alert(1)",
            "not available",
            "Rural",
            "Autonomous College",
            "Private Un-Aided",
            "U-002",
            "Sample University",
            "State Private University",
        ])
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "aishe.xlsx")
            workbook.save(path)
            call_command("import_aishe_colleges", path)
            call_command("import_aishe_colleges", path)

        self.assertEqual(College.objects.count(), 2)
        existing.refresh_from_db()
        self.assertEqual(existing.name, "Updated college name")
        self.assertEqual(existing.official_website, "https://WWW.EXAMPLE.EDU")
        self.assertEqual(existing.admission_details, "Locally maintained admission notes")
        self.assertEqual(existing.source_as_of, date(2026, 12, 14))
        new_college = College.objects.get(aishe_code="C-200")
        self.assertEqual(new_college.official_website, "")
        self.assertTrue(new_college.is_published)


class CollegeCatalogApiTests(APITestCase):
    def setUp(self):
        self.college = College.objects.create(
            name="Kerala Engineering College",
            district="Ernakulam",
            college_type="Government",
            is_published=True,
        )
        self.hidden_college = College.objects.create(
            name="Unpublished College",
            district="Ernakulam",
            is_published=False,
        )
        self.course = Course.objects.create(
            name="Civil Engineering",
            information_source="https://example.org/civil",
            last_verified_at=date(2026, 12, 1),
            verification_status=Course.VerificationStatus.VERIFIED,
            is_published=True,
        )
        self.hidden_course = Course.objects.create(
            name="Draft Course",
            is_published=False,
        )
        CourseOffering.objects.create(
            college=self.college,
            course=self.course,
            admission_details="Apply through the official admissions portal.",
        )
        CourseOffering.objects.create(
            college=self.college,
            course=self.hidden_course,
        )

    def test_college_search_returns_published_colleges_and_courses(self):
        response = self.client.get(
            reverse("college-list-api"),
            {"district": "ernakulam"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["results"]
        self.assertEqual([item["id"] for item in results], [self.college.pk])
        offerings = results[0]["course_offerings"]
        self.assertEqual(len(offerings), 1)
        self.assertEqual(offerings[0]["course_name"], "Civil Engineering")

    def test_college_comparison_requires_two_ids(self):
        response = self.client.get(
            reverse("college-compare-api"),
            {"ids": str(self.college.pk)},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
