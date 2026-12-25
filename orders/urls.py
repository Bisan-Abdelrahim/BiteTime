from django.urls import path

from .views import OrderListCreateView, OrderDetailView

from .modification_views import (
    OrderModificationListCreateView,
    OrderModificationApproveView,
    OrderModificationRejectView,
)

from .workflow_views import (
    QueueOrderView,
    StartPrepView,
    MarkReadyView,
    ServeOrderView,
    CancelOrderView,
)

from .eta_views import OrderETAUpdateView


urlpatterns = [
    path("", OrderListCreateView.as_view(),
         name="order-list-create"),

    path("<int:pk>/", OrderDetailView.as_view(),
         name="order-detail"),

    path("<int:order_id>/modifications/",
         OrderModificationListCreateView.as_view(),
         name="order-modifications"),

    path("<int:order_id>/modifications/<int:modification_id>/approve/",
         OrderModificationApproveView.as_view(),
         name="order-modification-approve"),

    path("<int:order_id>/modifications/<int:modification_id>/reject/",
         OrderModificationRejectView.as_view(),
         name="order-modification-reject"),

    path("<int:pk>/queue/", QueueOrderView.as_view(),
         name="order-queue"),

    path("<int:pk>/start-prep/", StartPrepView.as_view(),
         name="order-start-prep"),

    path("<int:pk>/mark-ready/", MarkReadyView.as_view(),
         name="order-mark-ready"),

    path("<int:pk>/serve/", ServeOrderView.as_view(),
         name="order-serve"),

    path("<int:pk>/cancel/", CancelOrderView.as_view(),
         name="order-cancel"),

    path("<int:pk>/estimated-ready/", OrderETAUpdateView.as_view(),
         name="order-eta-update"),
]