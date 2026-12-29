from celery import shared_task
from celery.utils.log import get_task_logger
from django.utils import timezone

from .models import Order


logger = get_task_logger(__name__)


@shared_task
def archive_completed_orders():

    now = timezone.now()

    archived_count = Order.objects.filter(
        status__in=[
            Order.Status.SERVED,
            Order.Status.CANCELLED,
        ],
        completed_at__lte=now,
        archived_at__isnull=True,
    ).update(
        archived_at=now,
    )

    logger.info(
        "Archived %s completed orders.",
        archived_count,
    )

    return archived_count