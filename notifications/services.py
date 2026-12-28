from django.db import transaction

from .tasks import send_order_notification


def schedule_order_notification(*, order_id, status):

    transaction.on_commit(
        lambda: send_order_notification.delay(
            order_id,
            status,
        ),
        robust=True,
    )