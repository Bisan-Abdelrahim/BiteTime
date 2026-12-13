
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from restaurant.models import TableSession

from .models import WaiterShift


class ShiftAlreadyActive(Exception):
    pass


class NoActiveShift(Exception):
    pass


class ActiveSessionsExist(Exception):
    pass


@transaction.atomic
def start_waiter_shift(waiter):

    User = get_user_model()

    locked_waiter = User.objects.select_for_update().get(
        pk=waiter.pk
    )

    active_shift = WaiterShift.objects.filter(
        waiter=locked_waiter,
        ended_at__isnull=True,
    ).first()

    if active_shift:
        raise ShiftAlreadyActive

    return WaiterShift.objects.create(
        waiter=locked_waiter
    )


@transaction.atomic
def end_waiter_shift(waiter):

    User = get_user_model()

    locked_waiter = User.objects.select_for_update().get(
        pk=waiter.pk
    )

    active_shift = WaiterShift.objects.select_for_update().filter(
        waiter=locked_waiter,
        ended_at__isnull=True,
    ).first()

    if not active_shift:
        raise NoActiveShift

    has_active_sessions = TableSession.objects.filter(
        assigned_waiter=locked_waiter,
        status=TableSession.Status.ACTIVE,
    ).exists()

    if has_active_sessions:
        raise ActiveSessionsExist

    active_shift.ended_at = timezone.now()
    active_shift.save(update_fields=["ended_at"])

    return active_shift
