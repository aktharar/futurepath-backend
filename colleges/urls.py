from django.urls import path

from .views import CollegeCompareView, CollegeListView


urlpatterns = [
    path("", CollegeListView.as_view(), name="college-list-api"),
    path("compare/", CollegeCompareView.as_view(), name="college-compare-api"),
]
