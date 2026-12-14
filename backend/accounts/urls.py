from django.urls import path

from .views import (
    CsrfTokenView,
    LoginView,
    LogoutView,
    PasswordChangeView,
    ProfileView,
    RegistrationView,
)

app_name = "accounts"

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="csrf-token"),
    path("register/", RegistrationView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", ProfileView.as_view(), name="profile"),
    path("password/", PasswordChangeView.as_view(), name="password-change"),
]