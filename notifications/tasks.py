from celery import shared_task
from celery.utils.log import get_task_logger
from django.core.mail import send_mail
from django.conf import settings

from orders.models import Order


logger = get_task_logger(__name__)


@shared_task
def send_order_notification(order_id, status):

    order = (
        Order.objects.select_related("customer")
        .filter(pk=order_id)
        .first()
    )

    if order is None:
        return False

    if not order.customer.email:
        logger.warning(
            "Order %s customer has no email.",
            order_id,
        )
        return False

    if status == Order.Status.IN_PREP:

        subject = "Your order preparation has started"

        message = (
            f"Preparation of order #{order.id} "
            "has started."
        )

    elif status == Order.Status.READY:

        subject = "Your order is ready!"

        message = (
            f"Order #{order.id} is ready. "
            "Your waiter will serve it shortly."
        )

    else:
        return False

    return send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[order.customer.email],
        fail_silently=False,
    ) == 1