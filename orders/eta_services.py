from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.db.models import prefetch_related_objects

from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)

from restaurant.models import TableSession

from .models import Order
from .selectors import order_items_prefetch
from .workflow_services import InvalidOrderTransition


@transaction.atomic
def update_estimated_ready_at(*, chef, order_id, remaining_minutes):

    if chef.role != "CHEF":
        raise PermissionDenied()

    if type(remaining_minutes) is not int or not 1 <= remaining_minutes <= 1440:
        raise ValidationError("Invalid remaining minutes.")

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
        pk=order_id
    )

    if session.status != TableSession.Status.ACTIVE:
        raise InvalidOrderTransition("Table session is closed.")

    if order.status != Order.Status.IN_PREP:
        raise InvalidOrderTransition(
            "Only orders in preparation can have their ETA updated."
        )

    order.estimated_ready_at = (
        timezone.now()
        + timedelta(minutes=remaining_minutes)
    )

    order.save(update_fields=["estimated_ready_at"])

    prefetch_related_objects(
        [order],
        order_items_prefetch(),
    )

    return order