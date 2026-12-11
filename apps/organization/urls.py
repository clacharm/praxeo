from django.urls import path
from rest_framework.routers import SimpleRouter

from .api import EnrollmentViewSet, SemesterViewSet, StudentImportTemplateView, StudentImportView

router = SimpleRouter()
router.register("semesters", SemesterViewSet, basename="semester")
router.register("enrollments", EnrollmentViewSet, basename="enrollment")

urlpatterns = [
    *router.urls,
    path("departments/<str:code>/student-imports", StudentImportView.as_view(), name="student-import"),
    path(
        "departments/<str:code>/student-imports/template",
        StudentImportTemplateView.as_view(),
        name="student-import-template",
    ),
]
