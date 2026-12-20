from django.urls import path

from .views import (
    TableListView,
    TableSelectionView,
    WaiterCallCreateView,
)

from .waiter_views import (
    WaiterCallListView,
    WaiterCallResolveView,
)


urlpatterns = [
    path(
        "tables/",
        TableListView.as_view(),
        name="table-list",
    ),
    path(
        "tables/select/",
        TableSelectionView.as_view(),
        name="table-select",
    ),
    path(
        "sessions/<int:session_id>/call-waiter/",
        WaiterCallCreateView.as_view(),
        name="call-waiter",
    ),
    path(
        "waiter-calls/",
        WaiterCallListView.as_view(),
        name="waiter-call-list",
    ),
    path(
        "waiter-calls/<int:pk>/resolve/",
        WaiterCallResolveView.as_view(),
        name="waiter-call-resolve",
    ),
]