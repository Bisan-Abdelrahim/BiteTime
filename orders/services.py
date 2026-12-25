from django.db import transaction
from django.db.models import prefetch_related_objects

from rest_framework.exceptions import (
    APIException,
    NotFound,
    ValidationError,
)

from menu.models import MenuItem
from restaurant.models import TableSession

from .models import Order, OrderItem
from .selectors import order_items_prefetch


class ActiveOrderExists(APIException):

    status_code = 409
    default_code = "active_order_exists"


@transaction.atomic
def create_order(*, customer, table_session_id, items):

    if not items:
        raise ValidationError({
            "items": "An order must contain at least one item."
        })

    session = (
        TableSession.objects.select_for_update(of=("self",))
        .select_related("table")
        .filter(
            pk=table_session_id,
            status=TableSession.Status.ACTIVE,
        )
        .first()
    )

    if session is None:
        raise NotFound("Active table session not found.")

    if not session.customers.filter(pk=customer.pk).exists():
        raise NotFound("Active table session not found.")

    existing_order = Order.objects.filter(
        table_session=session,
        status__in=[
            Order.Status.PLACED,
            Order.Status.QUEUED,
            Order.Status.IN_PREP,
            Order.Status.READY,
        ],
    ).first()

    if existing_order is not None:
        raise ActiveOrderExists({
            "detail": "An active shared order already exists.",
            "order_id": str(existing_order.pk),
        })

    item_ids = set()

    for item in items:

        quantity = item.get("quantity", 1)

        if type(quantity) is not int or not 1 <= quantity <= 2**31 - 1:
            raise ValidationError({
                "items": "Invalid item quantity."
            })

        item_ids.add(item["menu_item_id"])

    available = (
        MenuItem.objects.select_for_update()
        .filter(
            pk__in=item_ids,
            is_available=True,
            category__is_active=True,
        )
        .order_by("pk")
    )

    prices = dict(
        available.values_list("pk", "price")
    )

    if len(prices) != len(item_ids):
        raise ValidationError({
            "items": "One or more menu items are unavailable."
        })

    order = Order.objects.create(
        customer=customer,
        table_session=session,
        table_number=session.table.number,
    )

    OrderItem.objects.bulk_create([
        OrderItem(
            order=order,
            menu_item_id=item["menu_item_id"],
            quantity=item.get("quantity", 1),
            unit_price_at_time=prices[item["menu_item_id"]],
            special_instructions=item.get("special_instructions", ""),
        )
        for item in items
    ])

    prefetch_related_objects(
        [order],
        order_items_prefetch(),
    )

    return order