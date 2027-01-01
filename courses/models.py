from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class CourseStream(models.Model):
    class Code(models.TextChoices):
        SCIENCE = "science", "Science"
        COMMERCE = "commerce", "Commerce"
        HUMANITIES = "humanities", "Humanities"
        VOCATIONAL = "vocational", "Vocational"

    code = models.CharField(max_length=20, choices=Code.choices, unique=True)

    class Meta:
        ordering = ("code",)

    def __str__(self):
        return self.get_code_display()


class EntranceExam(models.Model):
    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    official_website = models.URLField(blank=True)
    information_source = models.URLField(blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Course(models.Model):
    class VerificationStatus(models.TextChoices):
        UNVERIFIED = "unverified", "Unverified"
        VERIFIED = "verified", "Verified"
        NEEDS_REVIEW = "needs_review", "Needs review"

    name = models.CharField(max_length=200)
    streams = models.ManyToManyField(
        CourseStream,
        blank=True,
        related_name="courses",
    )
    description = models.TextField(blank=True)
    eligibility = models.TextField(blank=True)
    duration = models.CharField(max_length=100, blank=True)
    approximate_fee_min = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    approximate_fee_max = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    admission_process = models.TextField(blank=True)
    entrance_exams = models.ManyToManyField(
        EntranceExam,
        blank=True,
        related_name="courses",
    )
    career_opportunities = models.JSONField(default=list, blank=True)
    information_source = models.URLField(blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    verification_status = models.CharField(
        max_length=15,
        choices=VerificationStatus.choices,
        default=VerificationStatus.UNVERIFIED,
    )
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class CourseEligibility(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="eligibility_rules",
    )
    stream = models.ForeignKey(
        CourseStream,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eligibility_rules",
    )
    academic_year = models.CharField(max_length=9, blank=True)
    required_subjects = models.JSONField(default=list, blank=True)
    minimum_aggregate_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )
    additional_requirements = models.TextField(blank=True)
    information_source = models.URLField()
    last_verified_at = models.DateField(null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(minimum_aggregate_percentage__isnull=True)
                | (
                    Q(minimum_aggregate_percentage__gte=0)
                    & Q(minimum_aggregate_percentage__lte=100)
                ),
                name="eligibility_aggregate_percentage_range",
            ),
            models.CheckConstraint(
                condition=Q(is_verified=False)
                | Q(last_verified_at__isnull=False),
                name="verified_eligibility_has_verification_date",
            ),
        ]
        indexes = [
            models.Index(
                fields=("course", "is_verified"),
                name="course_elig_verified_idx",
            ),
        ]
        ordering = ("stream__code", "academic_year")

    def clean(self):
        super().clean()
        errors = {}
        subjects = self.required_subjects
        if (
            not isinstance(subjects, list)
            or any(not isinstance(subject, str) or not subject.strip() for subject in subjects)
        ):
            errors["required_subjects"] = "Enter a list of non-empty subject names."
        elif len({subject.strip().casefold() for subject in subjects}) != len(subjects):
            errors["required_subjects"] = "Required subject names must be unique."
        elif self.minimum_aggregate_percentage is not None and not subjects:
            errors["required_subjects"] = (
                "List the subjects used to calculate the official aggregate threshold."
            )
        if self.is_verified and not self.last_verified_at:
            errors["last_verified_at"] = (
                "A verification date is required for verified criteria."
            )
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        stream = self.stream.get_code_display() if self.stream_id else "All streams"
        return f"Eligibility for {self.course.name} ({stream})"


class CareerCourse(models.Model):
    career = models.ForeignKey(
        "careers.Career",
        on_delete=models.CASCADE,
        related_name="course_pathways",
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="career_pathways",
    )
    is_recommended = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("career", "course"),
                name="unique_course_per_career_pathway",
            )
        ]

    def __str__(self):
        return f"{self.course.name} for {self.career.name}"


class CourseOffering(models.Model):
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="college_offerings",
    )
    college = models.ForeignKey(
        "colleges.College",
        on_delete=models.CASCADE,
        related_name="course_offerings",
    )
    admission_details = models.TextField(blank=True)
    information_source = models.URLField(blank=True)
    last_verified_at = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("course", "college"),
                name="unique_course_offering_per_college",
            )
        ]

    def __str__(self):
        return f"{self.course.name} at {self.college.name}"
