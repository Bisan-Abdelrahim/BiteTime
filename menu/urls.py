from django.urls import path

from .views import (
    MenuListView,
    MenuThumbnailUploadView,
)


urlpatterns = [
    path(
        "",
        MenuListView.as_view(),
        name="menu-list",
    ),
    path(
        "<int:pk>/thumbnail/",
        MenuThumbnailUploadView.as_view(),
        name="menu-thumbnail",
    ),
]