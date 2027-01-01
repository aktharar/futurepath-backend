from django.db.models import Prefetch, Q
from rest_framework import generics
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
)

from config.api_utils import CatalogPagination, parse_comparison_ids
from courses.models import Course, CourseOffering

from .models import College
from .serializers import CollegeSerializer


def _published_colleges():
    return (
        College.objects.filter(is_published=True)
        .prefetch_related(
            Prefetch(
                "course_offerings",
                queryset=CourseOffering.objects.filter(
                    course__is_published=True,
                    course__verification_status=Course.VerificationStatus.VERIFIED,
                    course__information_source__gt="",
                    course__last_verified_at__isnull=False,
                ).select_related("course"),
                to_attr="published_offerings",
            )
        )
    )


@extend_schema_view(
    get=extend_schema(
        auth=[],
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, description="Search name or AISHE code."),
            OpenApiParameter("district", OpenApiTypes.STR),
            OpenApiParameter("state", OpenApiTypes.STR),
            OpenApiParameter("college_type", OpenApiTypes.STR),
            OpenApiParameter("university", OpenApiTypes.STR),
            OpenApiParameter("course_id", OpenApiTypes.INT),
        ],
    )
)
class CollegeListView(generics.ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = CollegeSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        colleges = _published_colleges()
        params = self.request.query_params
        search = params.get("q", "").strip()
        if search:
            colleges = colleges.filter(
                Q(name__icontains=search)
                | Q(aishe_code__icontains=search)
                | Q(affiliated_university_name__icontains=search)
            )

        for parameter, field in (
            ("district", "district"),
            ("state", "state"),
            ("college_type", "college_type"),
            ("university", "affiliated_university_name"),
        ):
            value = params.get(parameter, "").strip()
            if value:
                colleges = colleges.filter(**{f"{field}__icontains": value})

        course_id = params.get("course_id")
        if course_id:
            try:
                course_id = int(course_id)
            except ValueError as exc:
                raise ValidationError(
                    {"course_id": "Provide a positive integer course ID."}
                ) from exc
            if course_id < 1:
                raise ValidationError(
                    {"course_id": "Provide a positive integer course ID."}
                )
            colleges = colleges.filter(
                course_offerings__course_id=course_id,
                course_offerings__course__is_published=True,
                course_offerings__course__verification_status=(
                    Course.VerificationStatus.VERIFIED
                ),
                course_offerings__course__information_source__gt="",
                course_offerings__course__last_verified_at__isnull=False,
            )

        return colleges.distinct()


class CollegeCompareView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        responses={200: CollegeSerializer(many=True)},
        auth=[],
        parameters=[
            OpenApiParameter(
                "ids",
                OpenApiTypes.STR,
                required=True,
                description="Comma-separated published college IDs; provide at least two.",
            )
        ],
    )
    def get(self, request):
        ids = parse_comparison_ids(request)
        colleges = list(_published_colleges().filter(pk__in=ids))
        if len(colleges) != len(ids):
            raise NotFound("One or more selected colleges are unavailable.")
        by_id = {college.pk: college for college in colleges}
        return Response(CollegeSerializer([by_id[pk] for pk in ids], many=True).data)
