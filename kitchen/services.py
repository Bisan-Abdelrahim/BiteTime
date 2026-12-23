from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from orders.models import Order


def calculate_estimated_ready_at(order, *, now=None):

    now = now or timezone.now()

    prep_minutes = (
        order.items.aggregate(
            max_prep=Max("menu_item__estimated_prep_minutes")
        )["max_prep"] or 0
    )

    active_orders = (
        Order.objects.filter(
            status__in=[
                Order.Status.QUEUED,
                Order.Status.IN_PREP,
            ]
        )
        .exclude(pk=order.pk)
        .annotate(
            max_prep=Max(
                "items__menu_item__estimated_prep_minutes"
            )
        )
    )

    backlog_seconds = 0

    for active_order in active_orders:

        duration = (active_order.max_prep or 0) * 60

        if (
            active_order.status == Order.Status.IN_PREP
            and active_order.prep_started_at
        ):
            elapsed = (
                now - active_order.prep_started_at
            ).total_seconds()

            backlog_seconds += max(
                0,
                duration - elapsed,
            )

        else:
            backlog_seconds += duration

    return now + timedelta(
        minutes=prep_minutes,
        seconds=backlog_seconds,
    )