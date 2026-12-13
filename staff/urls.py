from django.urls import path

from .views import StartShiftView, EndShiftView

urlpatterns = [
    path(
        "shift/start/",
        StartShiftView.as_view(),
        name="shift-start",
    ),
    path(
        "shift/end/",
        EndShiftView.as_view(),
        name="shift-end",
    ),
]