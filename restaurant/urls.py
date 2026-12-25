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

from .session_views import (
    SessionSummaryView,
    SessionCloseView,
)


urlpatterns = [
    path("tables/", TableListView.as_view(),
         name="table-list"),

    path("tables/select/", TableSelectionView.as_view(),
         name="table-select"),

    path("sessions/<int:session_id>/call-waiter/",
         WaiterCallCreateView.as_view(),
         name="call-waiter"),

    path("waiter-calls/", WaiterCallListView.as_view(),
         name="waiter-call-list"),

    path("waiter-calls/<int:pk>/resolve/",
         WaiterCallResolveView.as_view(),
         name="waiter-call-resolve"),

    path("sessions/<int:session_id>/summary/",
         SessionSummaryView.as_view(),
         name="session-summary"),

    path("sessions/<int:session_id>/close/",
         SessionCloseView.as_view(),
         name="session-close"),
]