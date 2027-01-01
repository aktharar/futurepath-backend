from django.core.validators import MinValueValidator
from django.db import models


class AvailabilitySlot(models.Model):
    counsellor = models.ForeignKey(
        "counsellors.CounsellorProfile",
        on_delete=models.CASCADE,
        related_name="availability_slots",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ("starts_at",)
        constraints = [
            models.UniqueConstraint(
                fields=("counsellor", "starts_at", "ends_at"),
                name="unique_counsellor_availability_slot",
            )
        ]

    def __str__(self):
        return f"{self.counsellor.user.email}: {self.starts_at}"


class Booking(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        CONFIRMED = "confirmed", "Confirmed"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    student = models.ForeignKey(
        "students.StudentProfile",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    counsellor = models.ForeignKey(
        "counsellors.CounsellorProfile",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    availability_slot = models.ForeignKey(
        AvailabilitySlot,
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    student_message = models.TextField(blank=True)
    counsellor_notes = models.TextField(blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)
    fee_amount = models.DecimalField(
        max_digits=9,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Booking {self.pk}: {self.student.user.email}"
