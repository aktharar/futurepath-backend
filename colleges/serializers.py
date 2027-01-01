from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field

from courses.models import Course

from .models import College


class CollegeOfferingSerializer(serializers.Serializer):
    course_id = serializers.IntegerField(source="course.pk")
    course_name = serializers.CharField(source="course.name")
    admission_details = serializers.CharField(allow_blank=True)
    information_source = serializers.URLField(allow_blank=True)
    last_verified_at = serializers.DateField(allow_null=True)


class CollegeSerializer(serializers.ModelSerializer):
    course_offerings = serializers.SerializerMethodField()

    class Meta:
        model = College
        fields = (
            "id",
            "aishe_code",
            "name",
            "district",
            "state",
            "college_type",
            "management",
            "location",
            "year_of_establishment",
            "affiliated_university_name",
            "affiliated_university_type",
            "address",
            "official_website",
            "admission_details",
            "contact_email",
            "contact_phone",
            "information_source",
            "last_verified_at",
            "source_as_of",
            "course_offerings",
        )

    @extend_schema_field(CollegeOfferingSerializer(many=True))
    def get_course_offerings(self, college):
        offerings = getattr(college, "published_offerings", None)
        if offerings is None:
            offerings = college.course_offerings.filter(
                course__is_published=True,
                course__verification_status=Course.VerificationStatus.VERIFIED,
                course__information_source__gt="",
                course__last_verified_at__isnull=False,
            ).select_related("course")
        return CollegeOfferingSerializer(offerings, many=True).data
