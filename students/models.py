from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class StudentProfile(models.Model):
    class Stream(models.TextChoices):
        SCIENCE = "science", "Science"
        COMMERCE = "commerce", "Commerce"
        HUMANITIES = "humanities", "Humanities"
        VOCATIONAL = "vocational", "Vocational"
        UNDECIDED = "undecided", "Undecided"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    date_of_birth = models.DateField(null=True, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, default="Kerala")
    academic_year = models.CharField(max_length=9, blank=True)
    board = models.CharField(max_length=100, blank=True)
    stream = models.CharField(
        max_length=20,
        choices=Stream.choices,
        default=Stream.UNDECIDED,
    )
    subjects = models.JSONField(default=list, blank=True)
    career_preferences = models.JSONField(default=list, blank=True)
    is_profile_complete = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Student profile: {self.user.email}"


class StudentSubjectMark(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="subject_marks",
    )
    subject = models.CharField(max_length=100)
    marks_obtained = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    max_marks = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("student", "subject"),
                name="unique_subject_mark_per_student",
            ),
            models.CheckConstraint(
                condition=Q(marks_obtained__gte=0)
                & Q(max_marks__gt=0)
                & Q(marks_obtained__lte=F("max_marks")),
                name="student_marks_within_maximum",
            ),
        ]
        ordering = ("subject",)

    def __str__(self):
        return f"{self.subject} marks for {self.student.user.email}"


class StudentInterest(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="interests",
    )
    interest = models.CharField(max_length=100)
    priority = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("student", "interest"),
                name="unique_interest_per_student",
            ),
            models.CheckConstraint(
                condition=Q(priority__gte=1) & Q(priority__lte=5),
                name="student_interest_priority_range",
            ),
        ]
        ordering = ("-priority", "interest")

    def __str__(self):
        return f"{self.interest} for {self.student.user.email}"


class GuardianConsent(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        GRANTED = "granted", "Granted"
        DENIED = "denied", "Denied"
        REVOKED = "revoked", "Revoked"

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="guardian_consents",
    )
    guardian_name = models.CharField(max_length=150)
    guardian_email = models.EmailField()
    guardian_relationship = models.CharField(max_length=50)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    consent_version = models.CharField(max_length=30)
    recorded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.status} consent for {self.student.user.email}"


class SavedItem(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="saved_items",
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveBigIntegerField()
    item = GenericForeignKey("content_type", "object_id")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("student", "content_type", "object_id"),
                name="unique_saved_item_per_student",
            )
        ]
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.student.user.email} saved {self.content_type}"


class Recommendation(models.Model):
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name="recommendations",
    )
    assessment_attempt = models.ForeignKey(
        "assessments.AssessmentAttempt",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recommendations",
    )
    career = models.ForeignKey(
        "careers.Career",
        on_delete=models.PROTECT,
        related_name="student_recommendations",
    )
    match_score = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    rationale = models.TextField()
    is_ai_generated = models.BooleanField(default=False)
    disclaimer = models.CharField(
        max_length=255,
        default="Suggestions are informational and do not guarantee career outcomes.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.career.name} recommendation for {self.student.user.email}"
