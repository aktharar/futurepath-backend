from django.urls import path

from .views import CourseCompareView, CourseListView


urlpatterns = [
    path("", CourseListView.as_view(), name="course-list-api"),
    path("compare/", CourseCompareView.as_view(), name="course-compare-api"),
]
