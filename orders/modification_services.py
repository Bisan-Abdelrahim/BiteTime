from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError,
)

from menu.models import MenuItem
from restaurant.models import TableSession

from .models import Order, OrderItem, OrderModification


class ModificationConflict(APIException):

    status_code = 409
    default_detail = "Order modification conflict."
    default_code = "modification_conflict"


def get_locked_order(*, order_id, user):

    session_id = (
        Order.objects.filter(pk=order_id)
        .values_list("table_session_id", flat=True)
        .first()
    )

    if session_id is None:
        raise NotFound("Order not found.")

    session = TableSession.objects.select_for_update().get(
        pk=session_id
    )

    order = Order.objects.select_for_update().get(
        pk=order_id,
        table_session=session,
    )

    if user.role == "CUSTOMER":

        if not session.customers.filter(pk=user.pk).exists():
            raise NotFound("Order not found.")

    elif user.role == "WAITER":

        if session.assigned_waiter_id != user.pk:
            raise NotFound("Order not found.")

    else:
        raise PermissionDenied()

    if session.status != TableSession.Status.ACTIVE:
        raise ModificationConflict("Table session is closed.")

    if order.status != Order.Status.PLACED:
        raise ModificationConflict(
            "Only placed orders can be modified."
        )

    return order


def validate_changes(*, order, changes, snapshot_prices):

    existing_items = {
        item.id: item
        for item in OrderItem.objects.select_for_update().filter(
            order=order
        )
    }

    add_items = changes.get("add_items", [])
    update_items = changes.get("update_items", [])
    remove_ids = changes.get("remove_item_ids", [])

    update_ids = [
        item["order_item_id"]
        for item in update_items
    ]

    if len(update_ids) != len(set(update_ids)):
        raise ValidationError(
            "An order item cannot be updated twice."
        )

    if len(remove_ids) != len(set(remove_ids)):
        raise ValidationError(
            "An order item cannot be removed twice."
        )

    if set(update_ids) & set(remove_ids):
        raise ValidationError(
            "An item cannot be updated and removed together."
        )

    affected_ids = set(update_ids) | set(remove_ids)

    if not affected_ids.issubset(existing_items):
        raise ValidationError(
            "One or more items do not belong to this order."
        )

    remaining_count = (
        len(existing_items)
        - len(remove_ids)
        + len(add_items)
    )

    if remaining_count == 0:
        raise ValidationError(
            "An order must contain at least one item."
        )

    menu_ids = {
        item["menu_item_id"]
        for item in add_items
    }

    for item in update_items:

        existing = existing_items[item["order_item_id"]]

        if item.get("quantity", existing.quantity) > existing.quantity:
            menu_ids.add(existing.menu_item_id)

    available_prices = dict(
        MenuItem.objects.select_for_update()
        .filter(
            pk__in=menu_ids,
            is_available=True,
            category__is_active=True,
        )
        .order_by("pk")
        .values_list("pk", "price")
    )

    if len(available_prices) != len(menu_ids):
        raise ValidationError(
            "One or more menu items are unavailable."
        )

    if snapshot_prices:

        for item in add_items:
            item["unit_price_at_time"] = str(
                available_prices[item["menu_item_id"]]
            )

    return changes


def apply_changes(*, order, changes):

    OrderItem.objects.filter(
        order=order,
        pk__in=changes.get("remove_item_ids", []),
    ).delete()

    for item in changes.get("update_items", []):

        fields = {
            key: value
            for key, value in item.items()
            if key != "order_item_id"
        }

        OrderItem.objects.filter(
            order=order,
            pk=item["order_item_id"],
        ).update(**fields)

    OrderItem.objects.bulk_create([
        OrderItem(
            order=order,
            menu_item_id=item["menu_item_id"],
            quantity=item["quantity"],
            unit_price_at_time=item["unit_price_at_time"],
            special_instructions=item.get(
                "special_instructions", ""
            ),
        )
        for item in changes.get("add_items", [])
    ])


@transaction.atomic
def submit_modification(*, user, order_id, changes):

    order = get_locked_order(
        order_id=order_id,
        user=user,
    )

    if OrderModification.objects.filter(
        order=order,
        status=OrderModification.Status.PENDING,
    ).exists():

        raise ModificationConflict(
            "An existing modification is awaiting approval."
        )

    changes = validate_changes(
        order=order,
        changes=changes,
        snapshot_prices=True,
    )

    if user.role == "CUSTOMER":

        apply_changes(
            order=order,
            changes=changes,
        )

        return OrderModification.objects.create(
            order=order,
            requested_by=user,
            changes=changes,
            status=OrderModification.Status.APPLIED,
            decided_by=user,
            decided_at=timezone.now(),
        )

    return OrderModification.objects.create(
        order=order,
        requested_by=user,
        changes=changes,
        status=OrderModification.Status.PENDING,
    )


@transaction.atomic
def decide_modification(
    *,
    customer,
    order_id,
    modification_id,
    approved,
):

    if customer.role != "CUSTOMER":
        raise PermissionDenied()

    order = get_locked_order(
        order_id=order_id,
        user=customer,
    )

    if order.customer_id != customer.pk:
        raise PermissionDenied(
            "Only the order owner can approve modifications."
        )

    modification = (
        OrderModification.objects.select_for_update()
        .filter(
            pk=modification_id,
            order=order,
        )
        .first()
    )

    if modification is None:
        raise NotFound("Modification not found.")

    if modification.status != OrderModification.Status.PENDING:
        raise ModificationConflict(
            "This modification has already been processed."
        )

    if approved:

        validate_changes(
            order=order,
            changes=modification.changes,
            snapshot_prices=False,
        )

        apply_changes(
            order=order,
            changes=modification.changes,
        )

        modification.status = OrderModification.Status.APPROVED

    else:
        modification.status = OrderModification.Status.REJECTED

    modification.decided_by = customer
    modification.decided_at = timezone.now()

    modification.save(
        update_fields=[
            "status",
            "decided_by",
            "decided_at",
        ]
    )

    return modification