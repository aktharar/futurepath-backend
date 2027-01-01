from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from admissions.models import Admission
from accounts.models import User
from careers.models import Career, CareerCategory
from colleges.models import College
from courses.models import (
    Course,
    CourseEligibility,
    CourseOffering,
    CourseStream,
    EntranceExam,
)
from students.models import StudentProfile


class PublicPagesTests(TestCase):
    def test_public_pages_render(self):
        for url_name in ("home", "careers", "counsellors", "exams"):
            with self.subTest(page=url_name):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)

    def test_private_catalogs_require_login(self):
        for url_name in ("courses", "colleges", "assessments"):
            with self.subTest(page=url_name):
                path = reverse(url_name)
                response = self.client.get(path)
                self.assertRedirects(response, f"{reverse('login')}?next={path}")
        response = self.client.get(reverse("pathway_assessment"))
        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('pathway_assessment')}",
        )

    def test_private_catalogs_are_not_promoted_on_public_homepage(self):
        response = self.client.get(reverse("home"))
        self.assertNotContains(response, "Courses & colleges")
        self.assertNotContains(response, "Career assessments")

    def test_homepage_links_to_admin_sign_in(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Admin sign in")
        self.assertContains(response, reverse("admin_portal_login"))

    def test_dashboard_redirects_to_login_when_signed_out(self):
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard')}")

    def test_published_career_has_a_detail_page(self):
        category = CareerCategory.objects.create(name="Technology")
        career = Career.objects.create(
            category=category,
            name="Software developer",
            summary="Build and maintain software.",
            is_published=True,
        )

        listing = self.client.get(reverse("careers"))
        detail = self.client.get(reverse("career_detail", args=(career.pk,)))

        self.assertContains(listing, "Software developer")
        self.assertContains(detail, "Build and maintain software.")

    def test_college_directory_is_paginated_and_filterable(self):
        user = User.objects.create_user(email="asha@example.com", password="Safe-test-password-2026!")
        StudentProfile.objects.create(user=user)
        College.objects.bulk_create([
            College(
                aishe_code=f"C-{number}",
                name=f"Sample College {number}",
                state="Kerala" if number < 28 else "Karnataka",
                district="Kochi",
                college_type="Autonomous College" if number == 1 else "",
                management="Private Un-Aided" if number == 1 else "",
                is_published=True,
            )
            for number in range(1, 30)
        ])
        self.client.force_login(user)

        first_page = self.client.get(reverse("colleges"))
        second_page = self.client.get(reverse("colleges"), {"page": 2})
        filtered = self.client.get(
            reverse("colleges"),
            {"q": "Sample College 1", "state": "Kerala"},
        )
        keyword_filtered = self.client.get(reverse("colleges"), {"q": "Un-Aided"})
        no_matches = self.client.get(reverse("colleges"), {"q": "not a college"})

        self.assertEqual(first_page.context["page_obj"].paginator.count, 29)
        self.assertEqual(len(first_page.context["items"]), 24)
        self.assertEqual(len(second_page.context["items"]), 5)
        self.assertEqual(filtered.context["page_obj"].paginator.count, 11)
        self.assertEqual(keyword_filtered.context["page_obj"].paginator.count, 1)
        self.assertContains(no_matches, "No colleges match your search")

    def test_course_search_filters_streams_by_category_or_keyword(self):
        user = User.objects.create_user(email="asha@example.com", password="Safe-test-password-2026!")
        StudentProfile.objects.create(user=user)
        science = CourseStream.objects.create(code=CourseStream.Code.SCIENCE)
        commerce = CourseStream.objects.create(code=CourseStream.Code.COMMERCE)
        humanities = CourseStream.objects.create(code=CourseStream.Code.HUMANITIES)
        courses = [
            ("B.Sc. Physics", science),
            ("B.Com. Accounting and Finance", commerce),
            ("B.A. History", humanities),
        ]
        for name, stream in courses:
            course = Course.objects.create(
                name=name,
                is_published=True,
                information_source="https://example.org/course",
                last_verified_at=date(2026, 12, 1),
                verification_status=Course.VerificationStatus.VERIFIED,
            )
            course.streams.add(stream)
        self.client.force_login(user)

        by_keyword = self.client.get(reverse("courses"), {"q": "Humanities"})
        by_science_keyword = self.client.get(reverse("courses"), {"q": "Science"})
        by_commerce_keyword = self.client.get(reverse("courses"), {"q": "Commerce"})
        by_filter = self.client.get(reverse("courses"), {"stream": "science"})

        self.assertEqual(by_keyword.context["page_obj"].paginator.count, 1)
        self.assertEqual(by_keyword.context["items"][0]["name"], "B.A. History")
        self.assertEqual(by_keyword.context["search"], "Humanities")
        for response, category in (
            (by_keyword, "Humanities"),
            (by_science_keyword, "Science"),
            (by_commerce_keyword, "Commerce"),
            (by_filter, "Science"),
        ):
            self.assertGreater(response.context["page_obj"].paginator.count, 0)
            self.assertTrue(all(
                category in item["streams"]
                for item in response.context["items"]
            ))
        self.assertEqual(by_filter.context["page_obj"].paginator.count, 1)
        self.assertEqual(by_filter.context["items"][0]["name"], "B.Sc. Physics")


class AccountPagesTests(TestCase):
    password = "FuturePath-test-password-2026!"

    def test_registration_creates_student_profile_and_signs_user_in(self):
        response = self.client.post(reverse("register"), {
            "first_name": "Asha",
            "last_name": "Student",
            "email": "asha@example.com",
            "password1": self.password,
            "password2": self.password,
        })

        self.assertRedirects(response, reverse("dashboard"))
        user = User.objects.get(email="asha@example.com")
        self.assertTrue(user.check_password(self.password))
        self.assertTrue(StudentProfile.objects.filter(user=user).exists())
        self.assertTrue(response.wsgi_request.user.is_authenticated)

    def test_login_accepts_email_and_opens_dashboard(self):
        user = User.objects.create_user(email="asha@example.com", password=self.password)
        StudentProfile.objects.create(user=user)

        response = self.client.post(reverse("login"), {
            "username": "asha@example.com",
            "password": self.password,
        })

        self.assertRedirects(response, reverse("dashboard"))


    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(reverse("register"), {
            "first_name": "Asha",
            "last_name": "Student",
            "email": "asha@example.com",
            "password1": self.password,
            "password2": "not-the-same",
        })

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="asha@example.com").exists())

    def test_student_sections_and_profile_render(self):
        user = User.objects.create_user(email="asha@example.com", password=self.password)
        StudentProfile.objects.create(user=user)
        self.client.force_login(user)

        for section in ("recommendations", "saved", "bookings", "notifications", "payments", "chats"):
            with self.subTest(section=section):
                response = self.client.get(reverse("student_records", args=(section,)))
                self.assertEqual(response.status_code, 200)
        for page in ("courses", "colleges", "assessments"):
            with self.subTest(page=page):
                self.assertEqual(self.client.get(reverse(page)).status_code, 200)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

    def test_dashboard_links_to_private_catalogs(self):
        user = User.objects.create_user(email="asha@example.com", password=self.password)
        StudentProfile.objects.create(user=user)
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, reverse("courses"))
        self.assertContains(response, reverse("colleges"))
        self.assertContains(response, reverse("assessments"))

    def test_pathway_assessment_recommends_study_paths_with_salary_and_eligibility(self):
        user = User.objects.create_user(email="asha@example.com", password=self.password)
        StudentProfile.objects.create(user=user)
        Course.objects.create(
            name="B.Sc. Computer Science",
            eligibility="Class 12 or equivalent; Mathematics may be required.",
            duration="Typically 3-4 years",
            career_opportunities=["Junior developer → software engineer"],
            is_published=True,
            information_source="https://example.org/computer-science",
            last_verified_at=date(2026, 12, 1),
            verification_status=Course.VerificationStatus.VERIFIED,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("pathway_assessment"), {
            "area": "technology",
            "stage": "class_12",
            "work_style": "analytical",
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Further-study options")
        self.assertContains(response, "Indicative early-career salary")
        self.assertContains(response, "₹3–10 lakh per year")
        self.assertContains(response, "Class 12 or equivalent")
        self.assertContains(response, "software engineer")
        self.assertContains(response, "Another option to compare")

    def test_assessment_catalog_links_to_study_path_finder(self):
        user = User.objects.create_user(email="asha@example.com", password=self.password)
        StudentProfile.objects.create(user=user)
        self.client.force_login(user)

        response = self.client.get(reverse("assessments"))

        self.assertContains(response, "Find a direction for your next studies")
        self.assertContains(response, reverse("pathway_assessment"))

    def test_course_detail_shows_job_path(self):
        user = User.objects.create_user(email="asha@example.com", password=self.password)
        StudentProfile.objects.create(user=user)
        course = Course.objects.create(
            name="B.Sc. Computer Science",
            career_opportunities=["Junior developer → software engineer → technical lead"],
            is_published=True,
            information_source="https://example.org/computer-science",
            last_verified_at=date(2026, 12, 1),
            verification_status=Course.VerificationStatus.VERIFIED,
        )
        stream = CourseStream.objects.create(code=CourseStream.Code.SCIENCE)
        course.streams.add(stream)
        self.client.force_login(user)

        response = self.client.get(reverse("course_detail", args=(course.pk,)))

        self.assertContains(response, "Typical job paths")
        self.assertContains(response, "Study streams")
        self.assertContains(response, "Science")
        self.assertContains(response, "Junior developer")

    def test_course_detail_shows_verified_course_and_admission_information_only(self):
        user = User.objects.create_user(email="asha@example.com", password="Safe-test-password-2026!")
        StudentProfile.objects.create(user=user)
        course = Course.objects.create(
            name="B.Sc. Verified Course",
            eligibility="Plus Two with relevant subjects",
            duration="3 years",
            approximate_fee_min=Decimal("1200"),
            approximate_fee_max=Decimal("3400"),
            is_published=True,
            information_source="https://example.org/course",
            last_verified_at=date(2026, 12, 1),
            verification_status=Course.VerificationStatus.VERIFIED,
        )
        science = CourseStream.objects.create(code=CourseStream.Code.SCIENCE)
        CourseEligibility.objects.create(
            course=course,
            stream=science,
            academic_year="2026-27",
            required_subjects=["Physics", "Mathematics"],
            minimum_aggregate_percentage=Decimal("50"),
            information_source="https://example.org/eligibility",
            last_verified_at=date(2026, 12, 1),
            is_verified=True,
        )
        CourseEligibility.objects.create(
            course=course,
            additional_requirements="UNVERIFIED eligibility secret",
            information_source="https://example.org/draft-eligibility",
        )
        exam = EntranceExam.objects.create(
            name="Verified Entrance Exam",
            information_source="https://example.org/exam",
            last_verified_at=date(2026, 12, 1),
            is_published=True,
        )
        hidden_exam = EntranceExam.objects.create(
            name="UNVERIFIED exam secret",
            information_source="https://example.org/draft-exam",
        )
        course.entrance_exams.add(exam, hidden_exam)
        college = College.objects.create(
            name="Verified College",
            district="Kochi",
            affiliated_university_name="Verified University",
            information_source="https://example.org/college",
            last_verified_at=date(2026, 12, 1),
            is_published=True,
        )
        offering = CourseOffering.objects.create(
            course=course,
            college=college,
            admission_details="Course offered at the verified campus.",
            information_source="https://example.org/offering",
            last_verified_at=date(2026, 12, 1),
        )
        Admission.objects.create(
            offering=offering,
            title="Verified 2026-27 Admissions",
            academic_year="2026-27",
            opening_date=date(2026, 5, 1),
            application_deadline=date(2026, 6, 1),
            entrance_exam=exam,
            details="Apply using the official notice.",
            information_source="https://example.org/admission",
            last_verified_at=date(2026, 12, 1),
            verification_status=Admission.VerificationStatus.VERIFIED,
            is_published=True,
        )
        Admission.objects.create(
            offering=offering,
            title="UNVERIFIED deadline secret",
            academic_year="2026-27",
            information_source="https://example.org/draft-admission",
        )
        hidden_college = College.objects.create(
            name="UNVERIFIED college secret",
            is_published=True,
        )
        CourseOffering.objects.create(
            course=course,
            college=hidden_college,
            information_source="https://example.org/draft-offering",
            last_verified_at=date(2026, 12, 1),
        )
        self.client.force_login(user)

        listing = self.client.get(reverse("courses"))
        response = self.client.get(reverse("course_detail", args=(course.pk,)))

        self.assertContains(listing, "Indicative fees: INR 1,200–3,400")
        self.assertContains(response, "Minimum aggregate: 50%")
        self.assertContains(response, "Verified Entrance Exam")
        self.assertContains(response, "Verified College")
        self.assertContains(response, "Verified 2026-27 Admissions")
        self.assertContains(response, "Applications open: May 1, 2026")
        self.assertContains(response, "Application deadline: Jun 1, 2026")
        for hidden_value in (
            "UNVERIFIED eligibility secret",
            "UNVERIFIED exam secret",
            "UNVERIFIED college secret",
            "UNVERIFIED deadline secret",
        ):
            with self.subTest(hidden_value=hidden_value):
                self.assertNotContains(response, hidden_value)


class AdminPortalTests(TestCase):
    password = "FuturePath-Admin-test-password-2027!"

    def setUp(self):
        self.admin = User.objects.create_superuser(
            email="portal-admin@example.com",
            password=self.password,
        )

    def test_admin_portal_requires_login_and_renders_dashboard_after_login(self):
        dashboard_url = reverse("admin_portal_dashboard")
        login_url = reverse("admin_portal_login")
        response = self.client.get(dashboard_url)
        self.assertRedirects(response, f"{login_url}?next={dashboard_url}")

        response = self.client.post(login_url, {
            "username": self.admin.email,
            "password": self.password,
        })
        self.assertRedirects(response, dashboard_url)
        response = self.client.get(dashboard_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin dashboard")
        self.assertContains(response, "Student profiles")
        self.assertContains(response, "Monitoring report")

    def test_admin_dashboard_opens_management_pages_for_student_portal_features(self):
        self.client.force_login(self.admin)
        dashboard = self.client.get(reverse("admin_portal_dashboard"))

        self.assertContains(dashboard, "Student portal content")
        self.assertContains(dashboard, "Students and counselling")
        self.assertContains(dashboard, "Notifications, payments, and chats")
        self.assertContains(dashboard, reverse("dashboard"))

        admin_pages = (
            "admin:careers_career_changelist",
            "admin:assessments_assessment_changelist",
            "admin:assessments_assessmentattempt_changelist",
            "admin:bookings_booking_changelist",
            "admin:counsellors_counsellorprofile_changelist",
            "admin:notifications_notification_changelist",
            "admin:payments_payment_changelist",
            "admin:ai_guidance_chatsession_changelist",
            "admin:ai_guidance_chatmessage_changelist",
        )
        for page_name in admin_pages:
            with self.subTest(page=page_name):
                response = self.client.get(reverse(page_name))
                self.assertEqual(response.status_code, 200)

    def test_non_admin_cannot_sign_in_to_admin_portal(self):
        student = User.objects.create_user(
            email="student@example.com",
            password=self.password,
        )

        response = self.client.post(reverse("admin_portal_login"), {
            "username": student.email,
            "password": self.password,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "FuturePath administrators only")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_staff_admin_without_superuser_status_is_denied(self):
        staff_user = User.objects.create_user(
            email="staff@example.com",
            password=self.password,
            role=User.Role.ADMIN,
            is_staff=True,
        )

        response = self.client.post(reverse("admin_portal_login"), {
            "username": staff_user.email,
            "password": self.password,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "FuturePath administrators only")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_admin_sign_out_uses_post(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("admin_portal_logout"))

        self.assertRedirects(response, reverse("admin_portal_login"))
        self.assertNotIn("_auth_user_id", self.client.session)
