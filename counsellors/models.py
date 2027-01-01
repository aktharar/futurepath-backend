from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class CounsellorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="counsellor_profile",
    )
    qualifications = models.JSONField(default=list, blank=True)
    experience_years = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
    )
    bio = models.TextField(blank=True)
    languages = models.JSONField(default=list, blank=True)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Counsellor profile: {self.user.email}"
