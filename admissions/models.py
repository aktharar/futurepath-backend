from django.db import models
from django.db.models import F, Q


class Admission(models.Model):
    class VerificationStatus(models.TextChoices):
        NEEDS_REVIEW = "needs_review", "Needs review"
        VERIFIED = "verified", "Verified"

    offering = models.ForeignKey(
        "courses.CourseOffering",
        on_delete=models.CASCADE,
        related_name="admissions",
    )
    title = models.CharField(max_length=200)
    academic_year = models.CharField(max_length=9)
    opening_date = models.DateField(null=True, blank=True)
    application_deadline = models.DateField(null=True, blank=True)
    entrance_exam = models.ForeignKey(
        "courses.EntranceExam",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="admissions",
    )
    application_url = models.URLField(blank=True)
    details = models.TextField(blank=True)
    information_source = models.URLField()
    last_verified_at = models.DateField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=15,
        choices=VerificationStatus.choices,
        default=VerificationStatus.NEEDS_REVIEW,
    )
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("offering", "academic_year", "title"),
                name="unique_admission_per_offering_year_title",
            ),
            models.CheckConstraint(
                condition=Q(opening_date__isnull=True)
                | Q(application_deadline__isnull=True)
                | Q(application_deadline__gte=F("opening_date")),
                name="admission_deadline_on_or_after_opening",
            ),
            models.CheckConstraint(
                condition=Q(verification_status="needs_review")
                | Q(last_verified_at__isnull=False),
                name="verified_admission_has_verification_date",
            ),
        ]
        indexes = [
            models.Index(
                fields=("is_published", "verification_status", "academic_year"),
                name="admission_public_year_idx",
            ),
        ]
        ordering = ("application_deadline", "offering__college__name", "title")

    def __str__(self):
        return f"{self.title} - {self.offering.course.name}"
