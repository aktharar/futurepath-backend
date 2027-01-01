from django.contrib import admin

from .models import Career, CareerCategory


@admin.register(CareerCategory)
class CareerCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "stream")
    search_fields = ("name", "stream", "description")


@admin.register(Career)
class CareerAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "last_verified_at", "is_published")
    list_filter = ("category", "is_published")
    search_fields = ("name", "summary", "required_qualification", "eligibility")
    filter_horizontal = ("entrance_exams",)
