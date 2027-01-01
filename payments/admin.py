from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "student",
        "purpose",
        "amount",
        "currency",
        "status",
        "provider",
        "created_at",
    )
    list_filter = ("purpose", "status", "provider", "currency")
    search_fields = (
        "student__user__email",
        "provider_order_id",
        "provider_payment_id",
        "receipt_number",
    )
    readonly_fields = tuple(field.name for field in Payment._meta.fields)
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
