from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from assessments.models import Assessment
from admissions.models import Admission
from bookings.models import Booking
from careers.models import Career
from colleges.models import College
from counsellors.models import CounsellorProfile
from courses.models import (
    Course,
    CourseEligibility,
    CourseOffering,
    CourseStream,
    EntranceExam,
)
from notifications.models import Notification
from payments.models import Payment
from students.models import Recommendation, SavedItem, StudentProfile

from .forms import (
    PathwayAssessmentForm,
    RegistrationForm,
    SiteAuthenticationForm,
    StudentProfileForm,
    UserProfileForm,
)
from .pathways import match_pathways


CATALOGS = {
    "careers": {
        "title": "Explore careers",
        "intro": "Discover career paths, qualifications, and opportunities.",
        "model": Career,
        "queryset": lambda: Career.objects.filter(is_published=True).select_related("category"),
        "detail_name": "career_detail",
        "summary": "summary",
        "tag": "category.name",
        "place": "category.stream",
        "detail_fields": (
            ("Category", "category"),
            ("Summary", "summary"),
            ("Required qualification", "required_qualification"),
            ("Eligibility", "eligibility"),
        ),
    },
    "courses": {
        "title": "Explore courses",
        "intro": "Browse course options and typical career progressions.",
        "model": Course,
        "queryset": lambda: Course.objects.filter(
            is_published=True,
            verification_status=Course.VerificationStatus.VERIFIED,
            information_source__gt="",
            last_verified_at__isnull=False,
        ).prefetch_related("streams"),
        "detail_name": "course_detail",
        "summary": "description",
        "tag": "get_verification_status_display",
        "place": "duration",
        "detail_fields": (
            ("Description", "description"),
            ("Eligibility", "eligibility"),
            ("Duration", "duration"),
            ("Admission process", "admission_process"),
            ("Typical job paths", "career_opportunities"),
        ),
    },
    "colleges": {
        "title": "Explore colleges",
        "intro": "Search the AISHE higher-education directory by institution, AISHE code, or state.",
        "model": College,
        "queryset": lambda: College.objects.filter(is_published=True),
        "detail_name": "college_detail",
        "summary": "affiliated_university_name",
        "tag": "college_type",
        "place": "district",
        "detail_fields": (
            ("AISHE code", "aishe_code"),
            ("College type", "college_type"),
            ("Management", "management"),
            ("Location", "location"),
            ("Year established", "year_of_establishment"),
            ("Affiliated university", "affiliated_university_name"),
            ("University type", "affiliated_university_type"),
            ("Address", "address"),
            ("Admission details", "admission_details"),
            ("Contact email", "contact_email"),
            ("Contact phone", "contact_phone"),
            ("Official website", "official_website"),
            ("AISHE directory data as of", "source_as_of"),
        ),
    },
    "counsellors": {
        "title": "Meet counsellors",
        "intro": "Find an approved counsellor to help plan your next steps.",
        "model": CounsellorProfile,
        "queryset": lambda: CounsellorProfile.objects.filter(is_approved=True).select_related("user"),
        "detail_name": "counsellor_detail",
        "summary": "bio",
        "tag": "experience_years",
        "place": "languages",
        "detail_fields": (
            ("About", "bio"),
            ("Experience", "experience_years"),
            ("Qualifications", "qualifications"),
            ("Languages", "languages"),
        ),
    },
    "exams": {
        "title": "Entrance exams",
        "intro": "Review published entrance exams and their official resources.",
        "model": EntranceExam,
        "queryset": lambda: EntranceExam.objects.filter(is_published=True),
        "detail_name": "exam_detail",
        "summary": "description",
        "tag": "",
        "place": "",
        "detail_fields": (
            ("Description", "description"),
            ("Official website", "official_website"),
        ),
    },
    "assessments": {
        "title": "Career assessments",
        "intro": "Explore study paths based on your interests and current education level.",
        "model": Assessment,
        "queryset": lambda: Assessment.objects.filter(is_active=True),
        "detail_name": "assessment_detail",
        "summary": "description",
        "tag": "version",
        "place": "",
        "detail_fields": (
            ("About this assessment", "description"),
            ("Version", "version"),
        ),
    },
}
PRIVATE_CATALOGS = {"courses", "colleges", "assessments"}


def home(request):
    return render(request, "web/home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            StudentProfile.objects.create(user=user)
        login(request, user)
        messages.success(request, "Your account is ready. Welcome to FuturePath!")
        return redirect("dashboard")
    return render(request, "web/auth_form.html", {
        "form": form,
        "title": "Create your account",
        "submit_label": "Create account",
        "alternate_text": "Already have an account?",
        "alternate_url": "login",
        "alternate_label": "Log in",
    })


class SiteLoginView(LoginView):
    template_name = "web/auth_form.html"
    authentication_form = SiteAuthenticationForm
    redirect_authenticated_user = True
    extra_context = {
        "title": "Welcome back",
        "submit_label": "Log in",
        "alternate_text": "New to FuturePath?",
        "alternate_url": "register",
        "alternate_label": "Create an account",
    }


@login_required
def dashboard(request):
    student = StudentProfile.objects.filter(user=request.user).first()
    context = {
        "student": student,
        "recent_recommendations": [],
        "upcoming_bookings": [],
        "saved_count": 0,
    }
    if student:
        context.update(
            recent_recommendations=Recommendation.objects.filter(student=student).select_related("career")[:3],
            upcoming_bookings=Booking.objects.filter(
                student=student,
                status__in=(Booking.Status.REQUESTED, Booking.Status.CONFIRMED),
            ).select_related("counsellor__user", "availability_slot")[:3],
            saved_count=SavedItem.objects.filter(student=student).count(),
        )
    return render(request, "web/dashboard.html", context)


@login_required
def pathway_assessment(request):
    form = PathwayAssessmentForm(request.GET or None)
    pathway_matches = []
    if form.is_valid():
        pathway_matches = match_pathways(
            form.cleaned_data["area"],
            form.cleaned_data["work_style"],
            form.cleaned_data["stage"],
        )
    return render(request, "web/pathway_assessment.html", {
        "form": form,
        "pathway_matches": pathway_matches,
    })


@login_required
def profile(request):
    student, _ = StudentProfile.objects.get_or_create(user=request.user)
    user_form = UserProfileForm(request.POST or None, instance=request.user, prefix="user")
    student_form = StudentProfileForm(request.POST or None, instance=student, prefix="student")
    if request.method == "POST" and user_form.is_valid() and student_form.is_valid():
        with transaction.atomic():
            user_form.save()
            profile = student_form.save(commit=False)
            profile.is_profile_complete = bool(
                profile.date_of_birth and profile.phone_number and profile.district and profile.state
            )
            profile.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("profile")
    return render(request, "web/profile.html", {
        "user_form": user_form,
        "student_form": student_form,
    })


def catalog(request, slug):
    if slug in PRIVATE_CATALOGS and not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), login_url=reverse("login"))
    config = CATALOGS[slug]
    queryset = config["queryset"]()
    context = {}
    if slug == "courses":
        search = request.GET.get("q", "").strip()
        selected_stream = request.GET.get("stream", "").strip().casefold()
        valid_streams = dict(CourseStream.Code.choices)
        if selected_stream not in valid_streams:
            selected_stream = ""

        category_search = {
            "science": CourseStream.Code.SCIENCE,
            "commerce": CourseStream.Code.COMMERCE,
            "humanities": CourseStream.Code.HUMANITIES,
            "humanity": CourseStream.Code.HUMANITIES,
            "arts": CourseStream.Code.HUMANITIES,
        }.get(search.casefold())
        if category_search:
            selected_stream = category_search

        if selected_stream:
            queryset = queryset.filter(streams__code=selected_stream).distinct()
        if search and not category_search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(eligibility__icontains=search)
            )
        page_obj = Paginator(queryset, 24).get_page(request.GET.get("page"))
        context.update({
            "search": search,
            "selected_stream": selected_stream,
            "stream_choices": CourseStream.Code.choices,
            "page_obj": page_obj,
            "pagination_label": "Course result pages",
        })
        catalog_items = page_obj.object_list
    elif slug == "colleges":
        search = request.GET.get("q", "").strip()
        state = request.GET.get("state", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(aishe_code__icontains=search)
                | Q(district__icontains=search)
                | Q(state__icontains=search)
                | Q(college_type__icontains=search)
                | Q(management__icontains=search)
                | Q(location__icontains=search)
                | Q(affiliated_university_aishe_code__icontains=search)
                | Q(affiliated_university_name__icontains=search)
            )
        if state:
            queryset = queryset.filter(state=state)
        page_obj = Paginator(queryset, 24).get_page(request.GET.get("page"))
        context.update({
            "search": search,
            "selected_state": state,
            "states": College.objects.filter(is_published=True)
            .order_by()
            .values_list("state", flat=True)
            .distinct()
            .order_by("state"),
            "page_obj": page_obj,
            "pagination_label": "College result pages",
        })
        catalog_items = page_obj.object_list
    else:
        catalog_items = queryset

    items = []
    for item in catalog_items:
        name = item.user.get_full_name() or item.user.email if slug == "counsellors" else item.name
        summary = _value(item, config["summary"])
        tag = _value(item, config["tag"])
        place = _value(item, config["place"])
        if slug == "colleges":
            place = ", ".join(value for value in (place, item.state) if value)
        items.append({
            "object": item,
            "name": name,
            "summary": summary,
            "tag": tag,
            "place": place,
            "fee_range": _course_fee_range(item) if slug == "courses" else "",
            "last_verified_at": item.last_verified_at if slug == "courses" else None,
            "code": item.aishe_code if slug == "colleges" else "",
            "job_paths": item.career_opportunities if slug == "courses" else [],
            "streams": [
                stream.get_code_display() for stream in item.streams.all()
            ] if slug == "courses" else [],
            "url": reverse(config["detail_name"], args=(item.pk,)),
        })
    context.update({
        "title": config["title"],
        "intro": config["intro"],
        "items": items,
    })
    return render(request, "web/catalog.html", context)


def catalog_detail(request, slug, pk):
    if slug in PRIVATE_CATALOGS and not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), login_url=reverse("login"))
    config = CATALOGS[slug]
    item = get_object_or_404(config["queryset"](), pk=pk)
    name = item.user.get_full_name() or item.user.email if slug == "counsellors" else item.name
    details = []
    for label, attr in config["detail_fields"]:
        value = _value(item, attr)
        if value:
            details.append({
                "label": label,
                "value": getattr(item, attr) if attr == "career_opportunities" else value,
                "is_list": attr == "career_opportunities",
            })
    if slug == "courses":
        stream_labels = [stream.get_code_display() for stream in item.streams.all()]
        if stream_labels:
            details.insert(0, {
                "label": "Study streams",
                "value": ", ".join(stream_labels),
                "is_list": False,
            })
        fee_range = _course_fee_range(item)
        if fee_range:
            details.append({
                "label": "Indicative fee range",
                "value": fee_range,
                "is_list": False,
            })
        verified_eligibility = CourseEligibility.objects.filter(
            course=item,
            is_verified=True,
            information_source__gt="",
            last_verified_at__isnull=False,
        ).select_related("stream")
        published_exams = item.entrance_exams.filter(
            is_published=True,
            information_source__gt="",
            last_verified_at__isnull=False,
        ).order_by("name")
        verified_admissions = Admission.objects.filter(
            is_published=True,
            verification_status=Admission.VerificationStatus.VERIFIED,
            information_source__gt="",
            last_verified_at__isnull=False,
        ).select_related("entrance_exam").order_by("application_deadline", "title")
        verified_offerings = CourseOffering.objects.filter(
            course=item,
            college__is_published=True,
            college__information_source__gt="",
            college__last_verified_at__isnull=False,
            information_source__gt="",
            last_verified_at__isnull=False,
        ).select_related("college").prefetch_related(
            Prefetch("admissions", queryset=verified_admissions),
        )
        course_context = {
            "eligibility_rules": verified_eligibility,
            "entrance_exams": published_exams,
            "course_offerings": verified_offerings,
            "verified_at": item.last_verified_at,
        }
    else:
        course_context = {}
    return render(request, "web/detail.html", {
        "title": name,
        "intro": config["title"],
        "details": details,
        "website": getattr(item, "official_website", "") or getattr(item, "information_source", ""),
        "back_url": reverse(slug),
        "questions": item.questions.all() if slug == "assessments" else (),
        **course_context,
    })


def _course_fee_range(course):
    minimum = course.approximate_fee_min
    maximum = course.approximate_fee_max
    if minimum is None and maximum is None:
        return ""

    def format_amount(amount):
        return f"{amount:,.2f}".rstrip("0").rstrip(".")

    if minimum is not None and maximum is not None:
        value = f"INR {format_amount(minimum)}–{format_amount(maximum)}"
    elif minimum is not None:
        value = f"From INR {format_amount(minimum)}"
    else:
        value = f"Up to INR {format_amount(maximum)}"
    return f"{value}; fee period not specified"


def _value(instance, dotted_field):
    if not dotted_field:
        return ""
    value = instance
    for part in dotted_field.split("."):
        value = getattr(value, part, "")
        if callable(value):
            value = value()
        if value is None:
            return ""
    if isinstance(value, (list, tuple)):
        return ", ".join(str(entry) for entry in value)
    return value


@login_required
def student_records(request, section):
    student = StudentProfile.objects.filter(user=request.user).first()
    if section == "recommendations":
        records = Recommendation.objects.filter(student=student).select_related("career") if student else []
        title, empty = "Your recommendations", "Recommendations will show here when they are available."
    elif section == "saved":
        records = SavedItem.objects.filter(student=student).select_related("content_type") if student else []
        title, empty = "Saved items", "Items you save will appear here."
    elif section == "bookings":
        records = Booking.objects.filter(student=student).select_related(
            "counsellor__user", "availability_slot"
        ) if student else []
        title, empty = "Counselling bookings", "Your counselling bookings will appear here."
    elif section == "notifications":
        records = Notification.objects.filter(recipient=request.user)
        title, empty = "Notifications", "You’re all caught up."
    elif section == "payments":
        records = Payment.objects.filter(student=student) if student else []
        title, empty = "Payment history", "Your payments will appear here."
    elif section == "chats":
        records = student.chat_sessions.all() if student else []
        title, empty = "Career guidance chats", "Your conversations will appear here."
    else:
        return redirect("dashboard")
    return render(request, "web/records.html", {
        "title": title,
        "records": records,
        "empty_message": empty,
        "section": section,
    })
