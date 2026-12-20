
from django.db.models import Exists, OuterRef

from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import NotFound

from accounts.permissions import IsCustomer

from .models import Table, TableSession
from .serializers import (
    TableListSerializer,
    TableSelectionSerializer,
)
from .services import select_table, NoAvailableWaiter
from .serializers import WaiterCallSerializer
from .services import call_waiter

class TableListView(generics.ListAPIView):

    serializer_class = TableListSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):

        active_sessions = TableSession.objects.filter(
            table=OuterRef("pk"),
            status=TableSession.Status.ACTIVE,
        )

        return (
            Table.objects
            .filter(is_active=True)
            .annotate(
                has_active_session=Exists(active_sessions)
            )
            .order_by("number")
        )


class TableSelectionView(APIView):

    permission_classes = [IsCustomer]

    def post(self, request):

        serializer = TableSelectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            session, created = select_table(
                customer=request.user,
                table_id=serializer.validated_data["table_id"],
                join_code=serializer.validated_data.get("join_code"),
            )

        except Table.DoesNotExist:
            raise NotFound("Table not found or inactive.")

        except NoAvailableWaiter:
            return Response(
                {
                    "detail": (
                        "No waiter is currently available. "
                        "Please try again later."
                    )
                },
                status=status.HTTP_409_CONFLICT,
            )

        waiter = session.assigned_waiter

        return Response(
            {
                "message": (
                    "Table selected successfully."
                    if created
                    else "Joined existing table session."
                ),
                "table_id": session.table_id,
                "table_number": session.table.number,
                "session_id": session.id,
                "join_code": session.join_code,
                "waiter": {
                    "id": waiter.id,
                    "name": waiter.get_full_name() or waiter.username,
                },
                "is_new_session": created,
            },
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
            headers={"Cache-Control": "no-store"},
        )


class WaiterCallCreateView(APIView):

    permission_classes = [IsCustomer]

    def post(self, request, session_id):

        waiter_call, created = call_waiter(
            customer=request.user,
            session_id=session_id,
        )

        return Response(
            WaiterCallSerializer(waiter_call).data,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )
