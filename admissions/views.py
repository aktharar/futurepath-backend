from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from config.api_utils import CatalogPagination
from courses.models import Course, CourseEligibility, EntranceExam
from students.models import StudentProfile
from students.permissions import IsStudent

from .models import Admission
from .serializers import (
    AdmissionSerializer,
    EligibilityAssessmentSerializer,
    EntranceExamSerializer,
)
from .services import assess_student_eligibility


def _public_admissions():
    return (
        Admission.objects.filter(
            is_published=True,
            verification_status=Admission.VerificationStatus.VERIFIED,
            offering__course__is_published=True,
            offering__course__verification_status=Course.VerificationStatus.VERIFIED,
            offering__course__information_source__gt="",
            offering__course__last_verified_at__isnull=False,
            offering__college__is_published=True,
        )
        .filter(
            Q(entrance_exam__isnull=True)
            | Q(
                entrance_exam__is_published=True,
                entrance_exam__last_verified_at__isnull=False,
                entrance_exam__information_source__gt="",
            )
        )
        .select_related(
            "offering__course",
            "offering__college",
            "entrance_exam",
        )
    )


class AdmissionListView(generics.ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = AdmissionSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        admissions = _public_admissions()
        params = self.request.query_params
        search = params.get("q", "").strip()
        if search:
            admissions = admissions.filter(
                Q(title__icontains=search)
                | Q(offering__course__name__icontains=search)
                | Q(offering__college__name__icontains=search)
            )

        for parameter, field in (
            ("academic_year", "academic_year"),
            ("course_id", "offering__course_id"),
            ("college_id", "offering__college_id"),
            ("entrance_exam_id", "entrance_exam_id"),
        ):
            value = params.get(parameter)
            if value:
                if parameter.endswith("_id"):
                    try:
                        value = int(value)
                    except ValueError as exc:
                        raise ValidationError(
                            {parameter: "Provide a valid integer ID."}
                        ) from exc
                    if value < 1:
                        raise ValidationError(
                            {parameter: "Provide a positive integer ID."}
                        )
                admissions = admissions.filter(**{field: value})
        return admissions


class EntranceExamListView(generics.ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = EntranceExamSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        exams = EntranceExam.objects.filter(
            is_published=True,
            last_verified_at__isnull=False,
            information_source__gt="",
        )
        search = self.request.query_params.get("q", "").strip()
        if search:
            exams = exams.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
            )
        return exams


class CourseEligibilityCheckView(APIView):
    permission_classes = (IsAuthenticated, IsStudent)

    @extend_schema(
        responses={200: EligibilityAssessmentSerializer},
        parameters=[
            OpenApiParameter(
                "academic_year",
                OpenApiTypes.STR,
                description="Optionally assess a specific academic-year rule.",
            )
        ],
    )
    def get(self, request, course_id):
        course = get_object_or_404(
            Course.objects.filter(
                is_published=True,
                verification_status=Course.VerificationStatus.VERIFIED,
                information_source__gt="",
                last_verified_at__isnull=False,
            ),
            pk=course_id,
        )
        rules = CourseEligibility.objects.filter(
            course=course,
            is_verified=True,
        ).select_related("stream")

        requested_year = request.query_params.get("academic_year", "").strip()
        if requested_year:
            rules = rules.filter(academic_year__in=("", requested_year))

        profile = StudentProfile.objects.filter(user=request.user).first()
        result = assess_student_eligibility(profile, rules)
        rule = result["rule"]
        response_data = {
            "course_id": course.pk,
            "course_name": course.name,
            "status": result["status"],
            "explanation": result["explanation"],
            "academic_year": rule.academic_year if rule else "",
            "information_source": rule.information_source if rule else None,
            "last_verified_at": rule.last_verified_at if rule else None,
            "required_subjects": rule.required_subjects if rule else [],
            "minimum_aggregate_percentage": (
                rule.minimum_aggregate_percentage if rule else None
            ),
            "calculated_aggregate_percentage": result["calculated_percentage"],
        }
        return Response(EligibilityAssessmentSerializer(response_data).data)
