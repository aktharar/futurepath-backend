from django.urls import path

from .views import AdmissionListView, CourseEligibilityCheckView, EntranceExamListView


urlpatterns = [
    path("", AdmissionListView.as_view(), name="admission-list-api"),
    path("exams/", EntranceExamListView.as_view(), name="entrance-exam-list-api"),
    path(
        "eligibility/<int:course_id>/",
        CourseEligibilityCheckView.as_view(),
        name="course-eligibility-check",
    ),
]
