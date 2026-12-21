from django.urls import path

from .views import (
    OrderListCreateView,
    OrderDetailView,
)

from .modification_views import (
    OrderModificationListCreateView,
    OrderModificationApproveView,
    OrderModificationRejectView,
)


urlpatterns = [
    path(
        "",
        OrderListCreateView.as_view(),
        name="order-list-create",
    ),
    path(
        "<int:pk>/",
        OrderDetailView.as_view(),
        name="order-detail",
    ),
    path(
        "<int:order_id>/modifications/",
        OrderModificationListCreateView.as_view(),
        name="order-modifications",
    ),
    path(
        "<int:order_id>/modifications/<int:modification_id>/approve/",
        OrderModificationApproveView.as_view(),
        name="order-modification-approve",
    ),
    path(
        "<int:order_id>/modifications/<int:modification_id>/reject/",
        OrderModificationRejectView.as_view(),
        name="order-modification-reject",
    ),
]