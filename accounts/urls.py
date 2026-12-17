from django.urls import path

from .views import (
    ChefAvatarUploadView,
    RegisterView,
    LoginView,
    RefreshView,
    LogoutView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("token/refresh/", RefreshView.as_view(), name="token_refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path(
    "profile/avatar/",
    ChefAvatarUploadView.as_view(),
    name="chef-avatar",
),
]