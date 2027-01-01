from django.contrib.auth.views import LogoutView
from django.urls import path

from . import admin_portal
from . import views


urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("login/", views.SiteLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path(
        "admin-portal/login/",
        admin_portal.AdminPortalLoginView.as_view(),
        name="admin_portal_login",
    ),
    path(
        "admin-portal/logout/",
        admin_portal.AdminPortalLogoutView.as_view(),
        name="admin_portal_logout",
    ),
    path(
        "admin-portal/",
        admin_portal.admin_portal_dashboard,
        name="admin_portal_dashboard",
    ),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.profile, name="profile"),
    path("careers/", views.catalog, {"slug": "careers"}, name="careers"),
    path("careers/<int:pk>/", views.catalog_detail, {"slug": "careers"}, name="career_detail"),
    path("courses/", views.catalog, {"slug": "courses"}, name="courses"),
    path("courses/<int:pk>/", views.catalog_detail, {"slug": "courses"}, name="course_detail"),
    path("colleges/", views.catalog, {"slug": "colleges"}, name="colleges"),
    path("colleges/<int:pk>/", views.catalog_detail, {"slug": "colleges"}, name="college_detail"),
    path("counsellors/", views.catalog, {"slug": "counsellors"}, name="counsellors"),
    path("counsellors/<int:pk>/", views.catalog_detail, {"slug": "counsellors"}, name="counsellor_detail"),
    path("exams/", views.catalog, {"slug": "exams"}, name="exams"),
    path("exams/<int:pk>/", views.catalog_detail, {"slug": "exams"}, name="exam_detail"),
    path("assessments/", views.catalog, {"slug": "assessments"}, name="assessments"),
    path("assessments/path-finder/", views.pathway_assessment, name="pathway_assessment"),
    path("assessments/<int:pk>/", views.catalog_detail, {"slug": "assessments"}, name="assessment_detail"),
    path("my/<str:section>/", views.student_records, name="student_records"),
]
