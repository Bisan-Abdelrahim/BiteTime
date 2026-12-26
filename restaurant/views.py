from django.db.models import Exists, OuterRef

from drf_spectacular.utils import extend_schema_view
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import NotFound

from accounts.permissions import IsCustomer
from config.exceptions import Conflict
from config.schema import operation

from .schema import TableSelectionResultSerializer
from .models import Table, TableSession

from .serializers import (
    TableListSerializer,
    TableSelectionSerializer,
    WaiterCallSerializer,
)

from .services import (
    select_table,
    NoAvailableWaiter,
    call_waiter,
)


@extend_schema_view(
    get=operation(
        "Tables", "List active tables", "CUSTOMER", {200: TableListSerializer(many=True)},
        description="Includes occupancy without exposing join codes.",
    ),
)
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


@extend_schema_view(
    post=operation(
        "Tables", "Select a table", "CUSTOMER",
        {200: TableSelectionResultSerializer, 201: TableSelectionResultSerializer},
        request=TableSelectionSerializer,
        description="Create a session (201) or join an existing one (200). "
                    "Only new members of an occupied table need its case-sensitive join code.",
        errors={
            400: "Invalid table selection.", 403: "Wrong role or incorrect join code.",
            404: "Table missing or inactive.", 409: "Join code required or no waiter available.",
        },
    ),
)
class TableSelectionView(APIView):

    permission_classes = [IsCustomer]

    def post(self, request):

        serializer = TableSelectionSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            session, created = select_table(
                customer=request.user,
                table_id=serializer.validated_data["table_id"],
                join_code=serializer.validated_data.get(
                    "join_code"
                ),
            )

        except Table.DoesNotExist:
            raise NotFound("Table not found or inactive.")

        except NoAvailableWaiter:
            raise Conflict(
                "No waiter is currently available. "
                "Please try again later.",
                code="no_available_waiter",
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
                    "name": waiter.get_full_name()
                    or waiter.username,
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


@extend_schema_view(
    post=operation(
        "Waiter calls", "Call the assigned waiter", "CUSTOMER in the active session",
        {200: WaiterCallSerializer, 201: WaiterCallSerializer},
        description="Returns the pending call (200) or creates one (201).",
        errors={400: "No waiter assigned.", 404: "Active session not found."},
    ),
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
