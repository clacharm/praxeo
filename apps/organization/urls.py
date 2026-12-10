from django.urls import path
from rest_framework.routers import SimpleRouter

from .api import EnrollmentViewSet, SemesterViewSet, StudentImportView

router = SimpleRouter()
router.register("semesters", SemesterViewSet, basename="semester")
router.register("enrollments", EnrollmentViewSet, basename="enrollment")

urlpatterns = [
    *router.urls,
    path("departments/<str:code>/student-imports", StudentImportView.as_view(), name="student-import"),
]
