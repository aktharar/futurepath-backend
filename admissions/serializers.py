from rest_framework import serializers

from courses.models import EntranceExam

from .models import Admission


class EntranceExamSerializer(serializers.ModelSerializer):
    class Meta:
        model = EntranceExam
        fields = (
            "id",
            "name",
            "description",
            "official_website",
            "information_source",
            "last_verified_at",
        )


class AdmissionSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(source="offering.course_id", read_only=True)
    course_name = serializers.CharField(source="offering.course.name", read_only=True)
    college_id = serializers.IntegerField(source="offering.college_id", read_only=True)
    college_name = serializers.CharField(source="offering.college.name", read_only=True)
    entrance_exam_name = serializers.CharField(
        source="entrance_exam.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Admission
        fields = (
            "id",
            "title",
            "course_id",
            "course_name",
            "college_id",
            "college_name",
            "academic_year",
            "opening_date",
            "application_deadline",
            "entrance_exam_name",
            "application_url",
            "details",
            "information_source",
            "last_verified_at",
        )


class EligibilityAssessmentSerializer(serializers.Serializer):
    course_id = serializers.IntegerField()
    course_name = serializers.CharField()
    status = serializers.ChoiceField(
        choices=(
            ("eligible", "Eligible"),
            ("not_eligible", "Not eligible"),
            ("insufficient_data", "Insufficient student data"),
            ("needs_manual_review", "Needs manual review"),
            ("not_assessed", "Not assessed"),
        )
    )
    explanation = serializers.CharField()
    academic_year = serializers.CharField(allow_blank=True)
    information_source = serializers.URLField(allow_null=True)
    last_verified_at = serializers.DateField(allow_null=True)
    required_subjects = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=True,
    )
    minimum_aggregate_percentage = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        allow_null=True,
    )
    calculated_aggregate_percentage = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        allow_null=True,
    )
