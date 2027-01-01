from django.db import models


class CareerCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    stream = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name_plural = "career categories"

    def __str__(self):
        return self.name


class Career(models.Model):
    category = models.ForeignKey(
        CareerCategory,
        on_delete=models.PROTECT,
        related_name="careers",
    )
    name = models.CharField(max_length=150)
    summary = models.TextField()
    required_qualification = models.TextField(blank=True)
    eligibility = models.TextField(blank=True)
    entrance_exams = models.ManyToManyField(
        "courses.EntranceExam",
        blank=True,
        related_name="careers",
    )
    job_opportunities = models.JSONField(default=list, blank=True)
    progression = models.JSONField(default=list, blank=True)
    information_source = models.URLField(blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(
                fields=("category", "name"),
                name="unique_career_name_per_category",
            )
        ]

    def __str__(self):
        return self.name
