from drf_spectacular.utils import extend_schema_view
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsWaiter
from config.exceptions import Conflict
from config.schema import operation

from .schema import EndedShiftSerializer, StartedShiftSerializer
from .services import (
    start_waiter_shift,
    end_waiter_shift,
    ShiftAlreadyActive,
    NoActiveShift,
    ActiveSessionsExist,
)


@extend_schema_view(
    post=operation(
        "Waiter shifts", "Start a shift", "WAITER", {201: StartedShiftSerializer},
        errors={409: "A shift is already active."},
    ),
)
class StartShiftView(APIView):

    permission_classes = [IsAuthenticated, IsWaiter]

    def post(self, request):

        try:
            shift = start_waiter_shift(request.user)

        except ShiftAlreadyActive:
            raise Conflict(
                "You already have an active shift.",
                code="shift_already_active",
            )

        return Response(
            {
                "message": "Shift started successfully.",
                "shift_id": shift.id,
                "started_at": shift.started_at,
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema_view(
    post=operation(
        "Waiter shifts", "End a shift", "WAITER", {200: EndedShiftSerializer},
        errors={400: "No active shift.", 409: "Active table sessions remain assigned."},
    ),
)
class EndShiftView(APIView):

    permission_classes = [IsAuthenticated, IsWaiter]

    def post(self, request):

        try:
            shift = end_waiter_shift(request.user)

        except NoActiveShift:
            raise ValidationError(
                "You don't have an active shift."
            )

        except ActiveSessionsExist:
            raise Conflict(
                "You cannot end your shift while "
                "you have active table sessions.",
                code="active_sessions_exist",
            )

        return Response(
            {
                "message": "Shift ended successfully.",
                "shift_id": shift.id,
                "ended_at": shift.ended_at,
            },
            status=status.HTTP_200_OK,
        )
