from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
)

from orders.models import Order

from .models import TableSession, WaiterCall


class SessionConflict(APIException):

    status_code = 409
    default_code = "session_conflict"
    default_detail = "Cannot close this session."


@transaction.atomic
def close_table_session(*, waiter, session_id):

    if waiter.role != "WAITER":
        raise PermissionDenied()

    session = (
        TableSession.objects.select_for_update()
        .filter(
            pk=session_id,
            assigned_waiter=waiter,
        )
        .first()
    )

    if session is None:
        raise NotFound("Table session not found.")

    if session.status == TableSession.Status.CLOSED:
        return session

    unfinished_orders = Order.objects.filter(
        table_session=session,
    ).exclude(
        status__in=[
            Order.Status.SERVED,
            Order.Status.CANCELLED,
        ]
    ).exists()

    if unfinished_orders:
        raise SessionConflict(
            "The session still has unfinished orders."
        )

    if WaiterCall.objects.filter(
        table_session=session,
        status=WaiterCall.Status.PENDING,
    ).exists():

        raise SessionConflict(
            "Resolve pending waiter calls before closing the session."
        )

    session.status = TableSession.Status.CLOSED
    session.closed_at = timezone.now()
    session.closed_by = waiter

    session.save(update_fields=[
        "status",
        "closed_at",
        "closed_by",
    ])

    return session