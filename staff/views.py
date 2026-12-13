
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsWaiter

from .services import (
    start_waiter_shift,
    end_waiter_shift,
    ShiftAlreadyActive,
    NoActiveShift,
    ActiveSessionsExist,
)


class StartShiftView(APIView):

    permission_classes = [IsAuthenticated, IsWaiter]

    def post(self, request):

        try:
            shift = start_waiter_shift(request.user)

        except ShiftAlreadyActive:
            return Response(
                {"detail": "You already have an active shift."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "message": "Shift started successfully.",
                "shift_id": shift.id,
                "started_at": shift.started_at,
            },
            status=status.HTTP_201_CREATED,
        )


class EndShiftView(APIView):

    permission_classes = [IsAuthenticated, IsWaiter]

    def post(self, request):

        try:
            shift = end_waiter_shift(request.user)

        except NoActiveShift:
            return Response(
                {"detail": "You don't have an active shift."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except ActiveSessionsExist:
            return Response(
                {
                    "detail": (
                        "You cannot end your shift while "
                        "you have active table sessions."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "message": "Shift ended successfully.",
                "shift_id": shift.id,
                "ended_at": shift.ended_at,
            },
            status=status.HTTP_200_OK,
        )
