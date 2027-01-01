from django.db import models


class College(models.Model):
    aishe_code = models.CharField(max_length=20, unique=True, null=True, blank=True)
    name = models.CharField(max_length=300)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, default="Kerala")
    college_type = models.CharField(max_length=100, blank=True)
    management = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=30, blank=True)
    year_of_establishment = models.PositiveSmallIntegerField(null=True, blank=True)
    affiliated_university_aishe_code = models.CharField(max_length=20, blank=True)
    affiliated_university_name = models.CharField(max_length=200, blank=True)
    affiliated_university_type = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    official_website = models.URLField(blank=True)
    admission_details = models.TextField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=30, blank=True)
    information_source = models.URLField(blank=True)
    last_verified_at = models.DateField(null=True, blank=True)
    source_as_of = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)
        indexes = [
            models.Index(fields=("state", "district"), name="college_state_district_idx"),
        ]

    def __str__(self):
        return self.name
