from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from .models import Course, EntranceExam


class EntranceExamSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = EntranceExam
        fields = (
            "id",
            "name",
            "official_website",
            "information_source",
            "last_verified_at",
        )


class CourseSerializer(serializers.ModelSerializer):
    streams = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field="code",
    )
    entrance_exams = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = (
            "id",
            "name",
            "streams",
            "description",
            "eligibility",
            "duration",
            "approximate_fee_min",
            "approximate_fee_max",
            "admission_process",
            "entrance_exams",
            "career_opportunities",
            "information_source",
            "last_verified_at",
            "verification_status",
        )

    @extend_schema_field(EntranceExamSummarySerializer(many=True))
    def get_entrance_exams(self, course):
        exams = getattr(course, "published_entrance_exams", None)
        if exams is None:
            exams = course.entrance_exams.filter(
                is_published=True,
                last_verified_at__isnull=False,
                information_source__gt="",
            )
        return EntranceExamSummarySerializer(exams, many=True).data
