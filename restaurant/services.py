
from django.db import transaction
from django.utils import timezone

from .models import Table, TableSession
from staff.models import WaiterShift


class NoAvailableWaiter(Exception):
    pass


@transaction.atomic
def select_table(customer, table_id):

    # Lock the selected table to prevent duplicate sessions.
    table = Table.objects.select_for_update().get(
        id=table_id,
        is_active=True,
    )

    # Reuse an existing active session.
    existing_session = TableSession.objects.filter(
        table=table,
        status=TableSession.Status.ACTIVE,
    ).select_related("assigned_waiter").first()

    if existing_session:
        existing_session.customers.add(customer)
        return existing_session, False

    # Lock active waiter shifts to coordinate assignments.
    active_shifts = list(
        WaiterShift.objects.select_for_update()
        .filter(
            ended_at__isnull=True,
            waiter__role="WAITER",
            waiter__is_active=True,
        )
        .select_related("waiter")
        .order_by("pk")
    )

    if not active_shifts:
        raise NoAvailableWaiter

    # Select the waiter with the lowest active table count.
    selected_shift = min(
        active_shifts,
        key=lambda shift: (
            TableSession.objects.filter(
                assigned_waiter=shift.waiter,
                status=TableSession.Status.ACTIVE,
            ).count(),
            shift.last_assigned_at is not None,
            shift.last_assigned_at or shift.started_at,
            shift.pk,
        ),
    )

    # Update the waiter's last assignment time.
    selected_shift.last_assigned_at = timezone.now()
    selected_shift.save(update_fields=["last_assigned_at"])

    # Create the session and assign its waiter.
    session = TableSession.objects.create(
        table=table,
        assigned_waiter=selected_shift.waiter,
    )

    session.customers.add(customer)

    return session, True
