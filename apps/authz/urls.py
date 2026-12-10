from django.urls import path

from . import dev_login, views

app_name = "authz"

urlpatterns = [
    path("login", views.LoginView.as_view(), name="login"),
    path("logout", views.LogoutView.as_view(), name="logout"),
    path("dev/", dev_login.DevLoginView.as_view(), name="dev-login"),
]
