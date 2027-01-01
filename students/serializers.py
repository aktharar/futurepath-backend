from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from .models import StudentInterest, StudentProfile, StudentSubjectMark


class StudentSubjectMarkSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=100)
    marks_obtained = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        min_value=0,
    )
    max_marks = serializers.DecimalField(
        max_digits=6,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )

    def validate_subject(self, value):
        return value.strip()

    def validate(self, attrs):
        if attrs["marks_obtained"] > attrs["max_marks"]:
            raise serializers.ValidationError(
                {"marks_obtained": "Marks cannot exceed the maximum marks."}
            )
        return attrs


class StudentInterestSerializer(serializers.Serializer):
    interest = serializers.CharField(max_length=100)
    priority = serializers.IntegerField(min_value=1, max_value=5, default=3)

    def validate_interest(self, value):
        return value.strip()


class StudentProfileSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    subjects = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
    )
    career_preferences = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
    )
    subject_marks = StudentSubjectMarkSerializer(many=True, required=False)
    interests = StudentInterestSerializer(many=True, required=False)

    class Meta:
        model = StudentProfile
        fields = (
            "id",
            "user_email",
            "date_of_birth",
            "phone_number",
            "district",
            "state",
            "academic_year",
            "board",
            "stream",
            "subjects",
            "subject_marks",
            "interests",
            "career_preferences",
            "is_profile_complete",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "user_email",
            "is_profile_complete",
            "created_at",
            "updated_at",
        )

    def validate_subject_marks(self, marks):
        subjects = [entry["subject"].casefold() for entry in marks]
        if len(subjects) != len(set(subjects)):
            raise serializers.ValidationError("Each subject can be entered only once.")
        return marks

    def validate_interests(self, interests):
        values = [entry["interest"].casefold() for entry in interests]
        if len(values) != len(set(values)):
            raise serializers.ValidationError("Each interest can be entered only once.")
        return interests

    @transaction.atomic
    def update(self, instance, validated_data):
        subject_marks = validated_data.pop("subject_marks", None)
        interests = validated_data.pop("interests", None)
        instance = super().update(instance, validated_data)

        if subject_marks is not None:
            StudentSubjectMark.objects.filter(student=instance).delete()
            StudentSubjectMark.objects.bulk_create(
                [
                    StudentSubjectMark(student=instance, **mark)
                    for mark in subject_marks
                ]
            )

        if interests is not None:
            StudentInterest.objects.filter(student=instance).delete()
            StudentInterest.objects.bulk_create(
                [
                    StudentInterest(student=instance, **interest)
                    for interest in interests
                ]
            )

        return instance
