from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import NotFound

from .models import WaiterCall, TableSession


@transaction.atomic
def resolve_waiter_call(*, waiter, call_id):

    waiter_call = (
        WaiterCall.objects.select_for_update(of=("self",))
        .filter(
            id=call_id,
            table_session__assigned_waiter=waiter,
            table_session__status=TableSession.Status.ACTIVE,
        )
        .first()
    )

    if waiter_call is None:
        raise NotFound("Waiter call not found.")

    if waiter_call.status == WaiterCall.Status.RESOLVED:
        return waiter_call

    waiter_call.status = WaiterCall.Status.RESOLVED
    waiter_call.resolved_at = timezone.now()

    waiter_call.save(
        update_fields=["status", "resolved_at"]
    )

    return waiter_call