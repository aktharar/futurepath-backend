from decimal import Decimal, InvalidOperation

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

from .models import Course, CourseStream, EntranceExam
from .serializers import CourseSerializer


def _parse_fee(value, parameter_name):
    if value is None:
        return None
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValidationError(
            {parameter_name: "Provide a valid non-negative amount."}
        ) from exc
    if not amount.is_finite() or amount < 0:
        raise ValidationError(
            {parameter_name: "Provide a valid non-negative amount."}
        )
    return amount


def _published_courses():
    return (
        Course.objects.filter(
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
            information_source__gt="",
            last_verified_at__isnull=False,
        )
        .prefetch_related(
            "streams",
            Prefetch(
                "entrance_exams",
                queryset=EntranceExam.objects.filter(
                    is_published=True,
                    last_verified_at__isnull=False,
                    information_source__gt="",
                ),
                to_attr="published_entrance_exams",
            ),
        )
    )


@extend_schema_view(
    get=extend_schema(
        auth=[],
        parameters=[
            OpenApiParameter("q", OpenApiTypes.STR, description="Search course text."),
            OpenApiParameter("stream", OpenApiTypes.STR, description="Stream code."),
            OpenApiParameter("duration", OpenApiTypes.STR, description="Duration text."),
            OpenApiParameter("min_fee", OpenApiTypes.STR, description="Minimum fee in INR."),
            OpenApiParameter("max_fee", OpenApiTypes.STR, description="Maximum fee in INR."),
        ],
    )
)
class CourseListView(generics.ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = CourseSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        courses = _published_courses()
        params = self.request.query_params
        search = params.get("q", "").strip()
        if search:
            courses = courses.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(eligibility__icontains=search)
            )

        stream = params.get("stream", "").strip().lower()
        if stream:
            if not CourseStream.objects.filter(code=stream).exists():
                raise ValidationError({"stream": "Unknown course stream."})
            courses = courses.filter(streams__code=stream)

        duration = params.get("duration", "").strip()
        if duration:
            courses = courses.filter(duration__icontains=duration)

        fee_min = _parse_fee(params.get("min_fee"), "min_fee")
        fee_max = _parse_fee(params.get("max_fee"), "max_fee")
        if fee_min is not None and fee_max is not None and fee_min > fee_max:
            raise ValidationError({"min_fee": "min_fee cannot exceed max_fee."})
        if fee_min is not None:
            courses = courses.filter(
                approximate_fee_max__isnull=False,
                approximate_fee_max__gte=fee_min,
            )
        if fee_max is not None:
            courses = courses.filter(
                approximate_fee_min__isnull=False,
                approximate_fee_min__lte=fee_max,
            )
        return courses.distinct()


class CourseCompareView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(
        responses={200: CourseSerializer(many=True)},
        auth=[],
        parameters=[
            OpenApiParameter(
                "ids",
                OpenApiTypes.STR,
                required=True,
                description="Comma-separated published course IDs; provide at least two.",
            )
        ],
    )
    def get(self, request):
        ids = parse_comparison_ids(request)
        courses = list(_published_courses().filter(pk__in=ids))
        if len(courses) != len(ids):
            raise NotFound("One or more selected courses are unavailable.")
        by_id = {course.pk: course for course in courses}
        return Response(CourseSerializer([by_id[pk] for pk in ids], many=True).data)
