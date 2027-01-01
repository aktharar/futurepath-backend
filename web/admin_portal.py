from datetime import timedelta

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.urls import reverse_lazy
from django.utils import timezone
from django.shortcuts import render
from django.views.decorators.debug import sensitive_post_parameters
from django.contrib.auth.decorators import user_passes_test
from assessments.models import Assessment
from bookings.models import Booking
from careers.models import Career
from counsellors.models import CounsellorProfile
from notifications.models import Notification

from accounts.models import User
from admissions.models import Admission
from colleges.models import College
from courses.models import Course
from data_collection.models import MonitoringJob, UpdateCandidate
from payments.models import Payment
from students.models import StudentProfile


def has_admin_access(user):
    return user.is_authenticated and user.is_superuser


class AdminPortalAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget = forms.EmailInput(
            attrs={"autocomplete": "username", "autofocus": True},
        )
        self.fields["password"].widget.attrs["autocomplete"] = "current-password"

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_superuser:
            raise ValidationError(
                "This sign-in is for FuturePath administrators only.",
                code="admin_access_required",
            )


class AdminPortalLoginView(LoginView):
    template_name = "admin_portal/login.html"
    authentication_form = AdminPortalAuthenticationForm
    redirect_authenticated_user = False
    next_page = reverse_lazy("admin_portal_dashboard")


class AdminPortalLogoutView(LogoutView):
    next_page = reverse_lazy("admin_portal_login")


@sensitive_post_parameters()
@user_passes_test(has_admin_access, login_url="admin_portal_login")
def admin_portal_dashboard(request):
    now = timezone.now()
    stats = {
        "students": StudentProfile.objects.count(),
        "published_careers": Career.objects.filter(is_published=True).count(),
        "verified_courses": Course.objects.filter(
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
        ).count(),
        "published_colleges": College.objects.filter(is_published=True).count(),
        "verified_admissions": Admission.objects.filter(
            is_published=True,
            verification_status=Admission.VerificationStatus.VERIFIED,
        ).count(),
        "active_assessments": Assessment.objects.filter(is_active=True).count(),
        "unapproved_counsellors": CounsellorProfile.objects.filter(is_approved=False).count(),
        "requested_bookings": Booking.objects.filter(
            status=Booking.Status.REQUESTED,
        ).count(),
        "unread_notifications": Notification.objects.filter(is_read=False).count(),
        "pending_updates": UpdateCandidate.objects.filter(
            status=UpdateCandidate.Status.PENDING,
        ).count(),
        "failed_jobs": MonitoringJob.objects.filter(
            status=MonitoringJob.Status.FAILED,
        ).count(),
        "successful_payments": Payment.objects.filter(
            status=Payment.Status.SUCCEEDED,
        ).count(),
    }
    recent_candidates = UpdateCandidate.objects.select_related(
        "source",
        "course",
    ).order_by("-detected_at")[:6]
    recent_jobs = MonitoringJob.objects.select_related(
        "source",
    ).order_by("-created_at")[:6]
    job_summary = MonitoringJob.objects.filter(
        created_at__gte=now - timedelta(days=7),
    ).values("status").annotate(total=Count("id"))

    return render(
        request,
        "admin_portal/dashboard.html",
        {
            "stats": stats,
            "recent_candidates": recent_candidates,
            "recent_jobs": recent_jobs,
            "job_summary": {row["status"]: row["total"] for row in job_summary},
        },
    )
