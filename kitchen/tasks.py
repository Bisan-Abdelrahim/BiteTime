from celery import shared_task
from celery.utils.log import get_task_logger
from django.utils import timezone

from orders.models import Order
from orders.workflow_services import (
    mark_order_ready_automatically,
)


logger = get_task_logger(__name__)


@shared_task
def check_ready_orders():

    order_ids = list(
        Order.objects.filter(
            status=Order.Status.IN_PREP,
            estimated_ready_at__lte=timezone.now(),
        ).values_list("id", flat=True)
    )

    updated_count = 0

    for order_id in order_ids:

        updated = mark_order_ready_automatically(
            order_id=order_id
        )

        if updated:
            updated_count += 1

            logger.info(
                "Order %s automatically marked as READY.",
                order_id,
            )

    return updated_count