from django.db.models import Prefetch

from .models import Order, OrderItem


def order_items_prefetch():
    return Prefetch("items", queryset=OrderItem.objects.select_related("menu_item"))


def get_orders_for_user(user):

    queryset = Order.objects.select_related(
        "customer",
        "table_session",
        "table_session__assigned_waiter",
    ).prefetch_related(order_items_prefetch()).order_by("-placed_at")

    if user.role == "CUSTOMER":
        return queryset.filter(
            table_session__customers=user
        )

    if user.role == "WAITER":
        return queryset.filter(
            table_session__assigned_waiter=user
        )

    if user.role == "CHEF":
        return queryset.filter(
            status__in=[
                Order.Status.QUEUED,
                Order.Status.IN_PREP,
                Order.Status.READY,
            ]
        )

    if user.role == "ADMIN":
        return queryset

    return queryset.none()
