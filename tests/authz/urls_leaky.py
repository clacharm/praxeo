from django.urls import include, path

from tests.authz.testapp.api import LeakyView

urlpatterns = [
    path("api/v1/leak", LeakyView.as_view()),
    path("", include("tests.authz.urls_testapp")),
]
