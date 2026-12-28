from django.db import transaction
from django.db.models import prefetch_related_objects
from django.utils import timezone
from notifications.services import schedule_order_notification

from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
)

from restaurant.models import TableSession
from kitchen.services import calculate_estimated_ready_at

from .models import Order, OrderModification
from .selectors import order_items_prefetch


class InvalidOrderTransition(APIException):

    status_code = 409
    default_detail = "Invalid order status transition."
    default_code = "invalid_order_transition"


TRANSITION_RULES = {
    "queue": {
        "role": "WAITER",
        "from": (Order.Status.PLACED,),
        "to": Order.Status.QUEUED,
    },
    "start-prep": {
        "role": "CHEF",
        "from": (Order.Status.QUEUED,),
        "to": Order.Status.IN_PREP,
    },
    "mark-ready": {
        "role": "CHEF",
        "from": (Order.Status.IN_PREP,),
        "to": Order.Status.READY,
    },
    "serve": {
        "role": "WAITER",
        "from": (Order.Status.READY,),
        "to": Order.Status.SERVED,
    },
    "cancel": {
        "role": "WAITER",
        "from": (
            Order.Status.PLACED,
            Order.Status.QUEUED,
        ),
        "to": Order.Status.CANCELLED,
    },
}


@transaction.atomic
def transition_order(*, user, order_id, action):

    rule = TRANSITION_RULES.get(action)

    if rule is None:
        raise InvalidOrderTransition("Unknown action.")

    if user.role != rule["role"]:
        raise PermissionDenied(
            "You cannot perform this action."
        )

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

    if user.role == "WAITER":

        if session.assigned_waiter_id != user.pk:
            raise NotFound("Order not found.")

    if session.status != TableSession.Status.ACTIVE:
        raise InvalidOrderTransition(
            "Table session is closed."
        )

    if order.status not in rule["from"]:
        raise InvalidOrderTransition(
            f"Cannot perform '{action}' "
            f"while order is {order.status}."
        )

    if action == "queue":

        if OrderModification.objects.filter(
            order=order,
            status=OrderModification.Status.PENDING,
        ).exists():

            raise InvalidOrderTransition(
                "Pending customer approval."
            )

    order.status = rule["to"]

    update_fields = ["status"]
    now = timezone.now()

    if action == "start-prep":

        order.prep_started_at = now

        order.estimated_ready_at = (
            calculate_estimated_ready_at(order, now=now)
        )

        update_fields.extend([
            "prep_started_at",
            "estimated_ready_at",
        ])

    elif action in ("serve", "cancel"):

        order.completed_at = now
        update_fields.append("completed_at")

    if action == "cancel":

        OrderModification.objects.filter(
            order=order,
            status=OrderModification.Status.PENDING,
        ).update(
            status=OrderModification.Status.REJECTED,
            decided_by=user,
            decided_at=now,
        )

    order.save(update_fields=update_fields)

    if action in ("start-prep", "mark-ready"):
        schedule_order_notification(
            order_id=order.pk,
            status=order.status,
        )

    prefetch_related_objects(
        [order],
        order_items_prefetch(),
    )

    return order

@transaction.atomic
def mark_order_ready_automatically(*, order_id):

    session_id = (
        Order.objects.filter(pk=order_id)
        .values_list("table_session_id", flat=True)
        .first()
    )

    if session_id is None:
        return False

    session = TableSession.objects.select_for_update().get(
        pk=session_id
    )

    order = (
        Order.objects.select_for_update()
        .filter(pk=order_id, table_session=session)
        .first()
    )

    if order is None:
        return False

    if session.status != TableSession.Status.ACTIVE:
        return False

    if order.status != Order.Status.IN_PREP:
        return False

    if order.estimated_ready_at is None:
        return False

    if timezone.now() < order.estimated_ready_at:
        return False

    order.status = Order.Status.READY
    order.save(update_fields=["status"])

    schedule_order_notification(
    order_id=order.pk,
    status=order.status,
)

    return True