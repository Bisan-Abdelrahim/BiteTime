
import secrets

from django.db import transaction
from django.utils import timezone

from .models import Table, TableSession
from staff.models import WaiterShift
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from .models import WaiterCall

class NoAvailableWaiter(Exception):
    pass


class JoinCodeRequired(APIException):
    status_code = 409
    default_detail = "A join code is required for this table."
    default_code = "join_code_required"


@transaction.atomic
def select_table(customer, table_id, join_code=None):

    # Lock the selected table to prevent duplicate sessions.
    table = Table.objects.select_for_update().get(
        id=table_id,
        is_active=True,
    )

    # Reuse an existing active session.
    existing_session = TableSession.objects.select_for_update(of=("self",)).filter(
        table=table,
        status=TableSession.Status.ACTIVE,
    ).select_related("assigned_waiter").first()

    if existing_session:
        if existing_session.assigned_waiter_id is None:
            raise NoAvailableWaiter
        if existing_session.customers.filter(pk=customer.pk).exists():
            return existing_session, False
        if not join_code:
            raise JoinCodeRequired
        if not join_code.isascii() or not secrets.compare_digest(
            join_code, existing_session.join_code
        ):
            raise PermissionDenied("Incorrect join code.")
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

@transaction.atomic
def call_waiter(*, customer, session_id):

    session = TableSession.objects.select_for_update().filter(
        id=session_id,
        status=TableSession.Status.ACTIVE,
        customers=customer,
    ).first()

    if session is None:
        raise NotFound("Active table session not found.")

    if session.assigned_waiter_id is None:
        raise ValidationError("No waiter assigned.")

    waiter_call, created = WaiterCall.objects.get_or_create(
        table_session=session,
        status=WaiterCall.Status.PENDING,
        defaults={
            "requested_by": customer,
        },
    )

    return waiter_call, created
