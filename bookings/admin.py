from django.contrib import admin

from .models import AvailabilitySlot, Booking


@admin.register(AvailabilitySlot)
class AvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = ("counsellor", "starts_at", "ends_at", "is_available")
    list_filter = ("is_available", "counsellor")
    search_fields = ("counsellor__user__email",)
    date_hierarchy = "starts_at"


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "student",
        "counsellor",
        "availability_slot",
        "status",
        "fee_amount",
        "created_at",
    )
    list_filter = ("status", "counsellor")
    search_fields = ("student__user__email", "counsellor__user__email")
    readonly_fields = ("student_message", "fee_amount", "created_at", "updated_at")
    date_hierarchy = "created_at"
